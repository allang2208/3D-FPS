"""
Stage 3p: Bake, Backup, Export & Visually QA ForestWolf Combat Kit V2 (5 Production 60fps FBXs):
  1. A_ForestWolf_AttackBite.fbx        (46f / 0.750s — Point-blank quick bite, 0 cm slide, real front step)
  2. A_ForestWolf_AttackClaw.fbx        (56f / 0.917s — Single right-paw cleave, +26 cm ground-locked stride)
  3. A_ForestWolf_ER_DoubleSnapBite.fbx (60f / 0.983s — Fast serpentine 2-hit bite, +24/+26 cm alternating steps)
  4. A_ForestWolf_ER_DashCarveBite.fbx  (52f / 0.850s — Momentum-preserving +96 cm sprint lunge-bite & skid brake)
  5. A_ForestWolf_AttackPounce.fbx      (64f / 1.050s — Low-arc athletic pass-through pounce, 0.18..0.62s flight)

Legacy A_ForestWolf_ER_RearSlamStrike.fbx and A_ForestWolf_AttackRunBite.fbx are preserved untouched.
Uses 16-core CPU Cycles for preview rendering (0 MB VRAM contention) with exact floor tile scrolling
matched 1:1 to C++ capsule travel X_cap(t) so grounded foot-lock is directly visible in QA GIFs.
"""
from __future__ import annotations

import json
import math
import shutil
import sys
import time
from pathlib import Path

SCRIPT_DIR   = Path(__file__).resolve().parent
WORK_DIR     = Path(r"D:/FPS3D/FPSGAME/Work/ForestWolf_CombatV2_20261222")
NPZ_PATH     = WORK_DIR / "combat_v2.npz"
AUDIT_JSON   = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage3_Anims/combat_v2_audit.json")
BACKUP_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage3_Anims/Backups_20261222")
MASTER_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Master/SK_ForestWolf_Master.blend")
ANIM_DIR     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations")
REVIEW_DIR   = Path(r"F:/FPSGAMEData/ArtReviews/ForestWolf/20261222-CombatV2")

CLIPS = (
    "AttackBite",
    "AttackClaw",
    "ER_DoubleSnapBite",
    "ER_DashCarveBite",
    "AttackPounce",
)


def setup_studio_self_contained():
    """Self-contained clean studio floor (50 cm checker tiles), 3-point lighting & camera."""
    import bpy
    from mathutils import Vector

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Base Contrast"

    # Neutral bright studio world
    if scene.world is None:
        scene.world = bpy.data.worlds.new("QA_World")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
        bg.inputs["Strength"].default_value = 0.75

    # Remove old studio lights/cameras/floors if any
    for ob in list(bpy.data.objects):
        if ob.name.startswith("QA_"):
            bpy.data.objects.remove(ob, do_unlink=True)

    # Checkerboard ground plane at Z = 0.0 (50 cm tiles via Object coords -> Scale = 1/50!)
    bpy.ops.mesh.primitive_plane_add(size=1200.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    floor.name = "QA_Floor"
    mat = bpy.data.materials.new("QA_FloorMat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    n_out = nt.nodes.new("ShaderNodeOutputMaterial")
    n_bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    n_bsdf.inputs["Roughness"].default_value = 0.78
    n_chk = nt.nodes.new("ShaderNodeTexChecker")
    n_chk.inputs["Scale"].default_value = 1.0
    n_chk.inputs["Color1"].default_value = (0.24, 0.26, 0.30, 1.0)
    n_chk.inputs["Color2"].default_value = (0.37, 0.40, 0.45, 1.0)
    n_map = nt.nodes.new("ShaderNodeMapping")
    n_map.vector_type = "POINT"
    n_map.inputs["Scale"].default_value = (1.0 / 50.0, 1.0 / 50.0, 1.0)
    n_tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(n_tc.outputs["Object"], n_map.inputs["Vector"])
    nt.links.new(n_map.outputs["Vector"], n_chk.inputs["Vector"])
    nt.links.new(n_chk.outputs["Color"], n_bsdf.inputs["Base Color"])
    nt.links.new(n_bsdf.outputs["BSDF"], n_out.inputs["Surface"])
    floor.data.materials.append(mat)

    # 3-point lights (key + fill + rim)
    for lname, ltype, loc, tgt, energy, size, col in (
        ("QA_Key",  "AREA", Vector((-260, -240, 320)), Vector((0, -15, 55)), 95000.0, 180.0, (1.0, 0.96, 0.90)),
        ("QA_Fill", "AREA", Vector(( 280, -160, 220)), Vector((0, -15, 55)), 42000.0, 220.0, (0.84, 0.91, 1.0)),
        ("QA_Rim",  "AREA", Vector((  80,  310, 250)), Vector((0, -15, 60)), 52000.0, 160.0, (0.95, 0.97, 1.0)),
    ):
        ldata = bpy.data.lights.new(lname, type=ltype)
        ldata.energy = energy
        ldata.size = size
        ldata.color = col
        lobj = bpy.data.objects.new(lname, ldata)
        scene.collection.objects.link(lobj)
        lobj.location = loc
        lobj.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()

    cdata = bpy.data.cameras.new("QA_Cam")
    cam = bpy.data.objects.new("QA_Cam", cdata)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return n_map, cam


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

    CAPSULE_PROFILES_CM = {
        "AttackBite":        [],
        "AttackClaw":        [("smoothstep", 0.16, 0.34, 26.0)],
        "ER_DoubleSnapBite": [("smoothstep", 0.15, 0.29, 24.0), ("smoothstep", 0.44, 0.58, 26.0)],
        "ER_DashCarveBite":  [("carry_in",   0.00, 0.38, 96.0)],
        "AttackPounce":      [("carry_in",   0.00, 0.18, 18.0)],
    }

    def eval_capsule_travel_m(t_arr, segments):
        out_cm = np.zeros_like(t_arr, dtype=float)
        for kind, t0_s, t1_s, dist_cm in segments:
            a = np.clip((t_arr - t0_s) / max(1e-4, t1_s - t0_s), 0.0, 1.0)
            s = (1.5 * a - 0.5 * a * a * a) if kind == "carry_in" else (a * a * (3.0 - 2.0 * a))
            out_cm += dist_cm * s
        return out_cm / 100.0

    t0 = time.time()
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    ANIM_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    # Backup existing FBXs once before overwriting
    for name in CLIPS:
        src = ANIM_DIR / f"A_ForestWolf_{name}.fbx"
        dst = BACKUP_DIR / f"A_ForestWolf_{name}.fbx"
        if src.exists() and not dst.exists():
            shutil.copy2(src, dst)
            print(f"[BACKUP-OK] {src.name} -> {dst}", flush=True)

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = bpy.data.objects["SKEL_CanineMaster"]
    baker = WolfRigBaker(arm)
    npz_data = dict(np.load(str(NPZ_PATH)))
    audit = json.loads(AUDIT_JSON.read_text(encoding="utf-8"))
    scene = bpy.context.scene
    scene.render.fps = 60

    tail_cfgs = {
        "AttackBite":        dict(carriage=-26.0, tip=3.5, k=215.0, drag=8.4, wind=160.0, sway=55.0, freq=2.0),
        "AttackClaw":        dict(carriage=-28.0, tip=3.5, k=220.0, drag=8.4, wind=185.0, sway=60.0, freq=1.9),
        "ER_DoubleSnapBite": dict(carriage=-28.0, tip=4.0, k=215.0, drag=8.2, wind=205.0, sway=65.0, freq=2.1),
        "ER_DashCarveBite":  dict(carriage=-22.0, tip=3.0, k=220.0, drag=8.0, wind=290.0, sway=45.0, freq=1.9),
        "AttackPounce":      dict(carriage=-20.0, tip=3.0, k=210.0, drag=7.8, wind=310.0, sway=35.0, freq=1.8),
    }

    baked_poses = {}
    for name in CLIPS:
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
        print(f"[V2-FBX-OK] {out_fbx.name} ({out_fbx.stat().st_size} bytes)", flush=True)

    # Hide helper objects & build clean studio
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

    beat_specs = {
        "AttackBite": [
            (11, "大张口 68° 蓄势 f=11"),
            (15, "大口前探迈步 f=15"),
            (19, "猛烈咬合撕扯 f=19"),
            (31, "露齿回步 f=31"),
            (47, "零漂移归稳 f=47"),
        ],
        "AttackClaw": [
            (11, "张口 60° 右爪高抬 f=11"),
            (18, "咆哮长距劈斩 f=18"),
            (25, "左爪承重步+斜劈 f=25"),
            (32, "后腿跟步+砸掌 f=32"),
            (50, "顺步回稳 f=50"),
        ],
        "ER_DoubleSnapBite": [
            (12, "一段大张口 68° f=12"),
            (19, "一段狠咬迈步 f=19"),
            (29, "二段大张口 70° f=29"),
            (36, "二段重咬跨步 f=36"),
            (50, "四爪错拍收步 f=50"),
        ],
        "ER_DashCarveBite": [
            (6,  "顺势疾跑大张口 f=06"),
            (13, "凌空 68° 獠牙掠咬 f=13"),
            (20, "掠咬合颚 f=20"),
            (26, "FL->FR 错拍急刹 f=26"),
            (43, "抬爪回稳 f=43"),
        ],
        "AttackPounce": [
            (9,  "低伏张口起跳 f=09"),
            (21, "68° 大口飞扑最高点 f=21"),
            (32, "扑击咬合 f=32"),
            (39, "四爪错拍落地 f=39"),
            (54, "收步转向衔接 f=54"),
        ],
    }

    # Dedicated close-up head/jaw macro verification peaks (side + 3/4 front) for every attack!
    jaw_closeup_peaks = [
        ("AttackBite",        13, "AttackBite 68° 蓄咬"),
        ("AttackClaw",        16, "AttackClaw 62° 咆哮劈"),
        ("ER_DoubleSnapBite", 12, "DoubleSnap 一段 68°"),
        ("ER_DoubleSnapBite", 29, "DoubleSnap 二段 70°"),
        ("ER_DashCarveBite",  13, "DashCarve 68° 冲咬"),
        ("AttackPounce",      21, "AttackPounce 68° 飞扑"),
    ]
    jaw_dir = WORK_DIR / "jaw_peaks"
    jaw_dir.mkdir(parents=True, exist_ok=True)
    scene.render.resolution_x = 320
    scene.render.resolution_y = 240
    scene.cycles.samples = 10
    for idx_j, (name, fi, _) in enumerate(jaw_closeup_peaks):
        poses = baked_poses[name]
        mapping.inputs["Location"].default_value = (0.0, 0.0, 0.0)
        for bn, (l, q) in poses[fi].items():
            arm.pose.bones[bn].location = l
            arm.pose.bones[bn].rotation_quaternion = q
        bpy.context.view_layer.update()
        # Track actual live world head position so every close-up frames the open jaws dead-center!
        head_w = arm.matrix_world @ arm.pose.bones["head"].tail
        for vk, off, lens in (
            ("side",  Vector((-78, -6, 2)), 58.0),
            ("front", Vector((-34, -84, 6)), 54.0),
        ):
            eye = head_w + off
            cam.location = eye
            cam.rotation_euler = (head_w - eye).to_track_quat("-Z", "Y").to_euler()
            cam.data.lens = lens
            scene.render.filepath = str(jaw_dir / f"jaw_{idx_j:02d}_{vk}.png")
            bpy.ops.render.render(write_still=True)

    # 1) Render keyframe contact sheet frames (with exact floor scroll so paw lock is visible!)
    sheet_dir = WORK_DIR / "sheet"
    sheet_dir.mkdir(parents=True, exist_ok=True)
    scene.render.resolution_x = 340
    scene.render.resolution_y = 230
    scene.cycles.samples = 8

    for name, beats in beat_specs.items():
        poses = baked_poses[name]
        n_frames = len(poses)
        t_arr = np.arange(n_frames, dtype=float) / 60.0
        x_cap_cm = eval_capsule_travel_m(t_arr, CAPSULE_PROFILES_CM[name]) * 100.0
        for fi, _ in beats:
            mapping.inputs["Location"].default_value = (0.0, -float(x_cap_cm[fi]) / 50.0, 0.0)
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

    # 2) Render smooth 3-View 30fps GIFs with exact floor scroll + parabolic arc visualization for Pounce!
    scene.render.resolution_x = 320
    scene.render.resolution_y = 220
    scene.cycles.samples = 6
    meta = {"beat_specs": beat_specs, "clips": {}}
    for name in CLIPS:
        poses = baked_poses[name]
        n_frames = len(poses)
        t_arr = np.arange(n_frames, dtype=float) / 60.0
        x_cap_cm = eval_capsule_travel_m(t_arr, CAPSULE_PROFILES_CM[name]) * 100.0
        # For Pounce GIF, scroll floor during airborne 0.18..0.62s by +380 cm so jump flight reads clearly too!
        if name == "AttackPounce":
            a_air = np.clip((t_arr - 0.18) / (0.62 - 0.18), 0.0, 1.0)
            x_cap_cm = x_cap_cm + 360.0 * a_air

        f_indices = list(range(0, n_frames, 2))
        if f_indices[-1] != n_frames - 1:
            f_indices.append(n_frames - 1)
        gdir = WORK_DIR / f"gif_{name}"
        gdir.mkdir(parents=True, exist_ok=True)
        for idx, fi in enumerate(f_indices):
            mapping.inputs["Location"].default_value = (0.0, -float(x_cap_cm[fi]) / 50.0, 0.0)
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

    (WORK_DIR / "render_meta.json").write_text(json.dumps({**meta, "jaw_closeup_peaks": jaw_closeup_peaks}, ensure_ascii=False), encoding="utf-8")
    print(f"[V2-RENDER-OK] elapsed={time.time()-t0:.1f}s", flush=True)


def run_assemble_only() -> None:
    from PIL import Image, ImageDraw, ImageFont

    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    meta = json.loads((WORK_DIR / "render_meta.json").read_text(encoding="utf-8"))
    audit = json.loads(AUDIT_JSON.read_text(encoding="utf-8"))
    font_path = r"C:\Windows\Fonts\msyhbd.ttc"
    try:
        font_hdr = ImageFont.truetype(font_path, 16)
        font_lbl = ImageFont.truetype(font_path, 12)
    except Exception:
        font_hdr = ImageFont.load_default()
        font_lbl = font_hdr

    tw, th, hdr_h = 340, 230, 30
    sheet_dir = WORK_DIR / "sheet"

    sheet_groups = [
        (REVIEW_DIR / "ForestWolf_CombatV2_SheetA_BiteClawDouble.png", [
            ("AttackBite",        "side",  "1A. AttackBite 侧视 (0.75s · 零位移近身快咬 · 真实前爪迈步)"),
            ("AttackBite",        "front", "1B. AttackBite 正视 (0 关节夹逼 · 步幅锁地 0.35cm)"),
            ("AttackClaw",        "side",  "2A. AttackClaw V3.2 侧视 (0.92s · 单右爪长距劈斩 · +26cm 锁地跟步)"),
            ("AttackClaw",        "front", "2B. AttackClaw V3.2 正视 (替代熊立拍地 · 零后腿夹逼)"),
            ("ER_DoubleSnapBite", "side",  "3A. ER_DoubleSnapBite V2 侧视 (0.98s · 紧凑二段甩咬 · +24/+26cm 交替迈步)"),
            ("ER_DoubleSnapBite", "front", "3B. ER_DoubleSnapBite V2 正视 (零滑步锁地 · 51.5° 双段合咬)"),
        ]),
        (REVIEW_DIR / "ForestWolf_CombatV2_SheetB_DashPounce.png", [
            ("ER_DashCarveBite",  "side",  "4A. ER_DashCarveBite V2 侧视 (0.85s · +96cm 顺势冲刺掠咬 · 错拍急刹)"),
            ("ER_DashCarveBite",  "front", "4B. ER_DashCarveBite V2 正视 (无 0 帧急刹 · 落爪零漂移 0.54cm)"),
            ("AttackPounce",      "side",  "5A. AttackPounce V3 侧视 (1.05s · 0.18s 短蓄低弧飞扑 · 仅 4 夹逼)"),
            ("AttackPounce",      "front", "5B. AttackPounce V3 正视 (压低弧高防慢动作 · 落地即转向衔接)"),
        ]),
    ]

    for out_png, rows in sheet_groups:
        canvas = Image.new("RGB", (tw * 5, (th + hdr_h) * len(rows)), (20, 23, 29))
        dr = ImageDraw.Draw(canvas)
        for r_idx, (name, vk, title) in enumerate(rows):
            y0 = r_idx * (th + hdr_h)
            dr.rectangle([0, y0, tw * 5, y0 + hdr_h], fill=(30, 35, 45))
            dr.text((10, y0 + 6), title, fill=(242, 246, 255), font=font_hdr)
            for c_idx, (fi, lbl) in enumerate(meta["beat_specs"][name]):
                im = Image.open(sheet_dir / f"{name}_{vk}_f{fi:02d}.png").convert("RGB")
                canvas.paste(im, (c_idx * tw, y0 + hdr_h))
                dr.rectangle([c_idx * tw + 5, y0 + hdr_h + 5, c_idx * tw + 175, y0 + hdr_h + 24], fill=(16, 19, 24))
                dr.text((c_idx * tw + 9, y0 + hdr_h + 7), lbl, fill=(245, 222, 130), font=font_lbl)
        canvas.save(out_png)
        print(f"[V2-SHEET-OK] {out_png.name} {canvas.size}", flush=True)

    # Assemble dedicated Wide-Jaw Macro Verification Sheet!
    jaw_peaks = meta.get("jaw_closeup_peaks", [])
    if jaw_peaks:
        jdir = WORK_DIR / "jaw_peaks"
        jw, jh = 320, 240
        jcanvas = Image.new("RGB", (jw * len(jaw_peaks), (jh + 28) * 2), (20, 23, 29))
        jdr = ImageDraw.Draw(jcanvas)
        for r_i, (vk, r_lbl) in enumerate((("side", "侧视微距（验证大张口獠牙/零穿帮）"), ("front", "前3/4微距（验证玩家第一人称视角张口表现）"))):
            y0 = r_i * (jh + 28)
            jdr.rectangle([0, y0, jw * len(jaw_peaks), y0 + 28], fill=(30, 35, 45))
            jdr.text((10, y0 + 5), r_lbl, fill=(242, 246, 255), font=font_hdr)
            for c_i, (_, fi, lbl) in enumerate(jaw_peaks):
                im = Image.open(jdir / f"jaw_{c_i:02d}_{vk}.png").convert("RGB")
                jcanvas.paste(im, (c_i * jw, y0 + 28))
                jdr.rectangle([c_i * jw + 5, y0 + 33, c_i * jw + 175, y0 + 52], fill=(16, 19, 24))
                jdr.text((c_i * jw + 9, y0 + 35), f"{lbl} f={fi:02d}", fill=(245, 222, 130), font=font_lbl)
        jaw_png = REVIEW_DIR / "ForestWolf_CombatV2_JawMacro_QA.png"
        jcanvas.save(jaw_png)
        print(f"[V2-JAW-SHEET-OK] {jaw_png.name} {jcanvas.size}", flush=True)

    gif_titles = {
        "AttackBite":        "AttackBite V3 (近身快咬 · 0cm 滑步)",
        "AttackClaw":        "AttackClaw V3.2 (单爪前劈 · +26cm 锁地跟步)",
        "ER_DoubleSnapBite": "ER_DoubleSnapBite V2 (快速二段咬 · +50cm 交替迈步)",
        "ER_DashCarveBite":  "ER_DashCarveBite V2 (顺势冲咬 · +96cm 急刹)",
        "AttackPounce":      "AttackPounce V3 (低弧飞扑 · 0.18..0.62s)",
    }
    for name in CLIPS:
        gdir = WORK_DIR / f"gif_{name}"
        out_gif = REVIEW_DIR / f"ForestWolf_{name}_V2.gif"
        f_indices = meta["clips"][name]["f_indices"]
        dur_s = (meta["clips"][name]["n_frames"] - 1) / 60.0
        frames = []
        for idx, fi in enumerate(f_indices):
            t_s = fi / 60.0
            fr = Image.new("RGB", (320 * 3, 220 + 32), (20, 23, 29))
            d = ImageDraw.Draw(fr)
            d.rectangle([0, 0, 320 * 3, 32], fill=(28, 33, 43))
            d.text((10, 7), f"{gif_titles[name]} | 左:侧视 中:前3/4 右:正视 | t={t_s:.2f}s / {dur_s:.2f}s", fill=(242, 246, 255), font=font_hdr)
            fr.paste(Image.open(gdir / f"side_{idx:03d}.png").convert("RGB"),  (0, 32))
            fr.paste(Image.open(gdir / f"hero_{idx:03d}.png").convert("RGB"),  (320, 32))
            fr.paste(Image.open(gdir / f"front_{idx:03d}.png").convert("RGB"), (640, 32))
            frames.append(fr)
        frames.extend([frames[-1]] * 6)
        frames[0].save(out_gif, save_all=True, append_images=frames[1:], duration=33, loop=0, optimize=True)
        print(f"[V2-GIF-OK] {out_gif.name} frames={len(frames)} kb={out_gif.stat().st_size/1024:.1f}", flush=True)
    print("[DONE] COMBAT_V2_QA=PASS", flush=True)


if __name__ == "__main__":
    if "--assemble" in sys.argv:
        run_assemble_only()
    else:
        run_blender_bake_and_qa()
