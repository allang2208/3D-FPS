"""Step 19: Blender 5.1 Headless 60fps Real-Mesh Retarget, 480Hz 170kg 6-Lantern Physics,
Exact Foot-Grounding & 2x2 Real-Time Looping Preview GIF for Top 4 Colab Chase Candidates.

Produces:
  - Ready-to-import 60fps FBXs:
      F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/ColabChaseUpgrade_20261218/Masters/A_ChainWatcher_Chase_<id>.fbx
  - 4x6 Cycles OptiX Real-Mesh Contact Sheet:
      F:/FPSGAMEData/ArtReviews/ChainWatcher/ColabChaseUpgrade_20261218/Sheet_ChainWatcher_ColabChase_Top4_MeshQA.png
  - 2x2 Real-Time Looping Real-Mesh GIF (12.5fps):
      F:/FPSGAMEData/ArtReviews/ChainWatcher/ColabChaseUpgrade_20261218/PREVIEW_ChainWatcher_ColabChase_Top4_Mesh.gif
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
from pathlib import Path
from typing import Dict, List

import numpy as np

if "--stitch" not in sys.argv:
    import bpy
    from mathutils import Vector

TOOLS_DIR = Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\ChainWatcher")
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import step4_retarget_and_polish_chain_watcher_blender as s4
import step10_polish_full_state_machine_blender as s10

SRC_ROOT     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher")
MASTER_BLEND = SRC_ROOT / "ChainWatcher_Master_V2_3.blend"
UPG_ROOT     = SRC_ROOT / "ColabChaseUpgrade_20261218"
MASTERS_DIR  = UPG_ROOT / "Masters"
REV_DIR      = Path(r"F:\FPSGAMEData\ArtReviews\ChainWatcher\ColabChaseUpgrade_20261218")
TILES_DIR    = REV_DIR / "_mesh_qa_tiles"
GIF_DIR      = REV_DIR / "_mesh_gif_tiles"

FPS = 60


def get_top4_specs() -> List[Dict]:
    # Exact 1-full-stride seamless slices (L->R->L verified via 2 foot-crossings, err 0.005..0.008)
    # Re-timed to heavy commanding 290 cm giant cadence (0.95s .. 1.08s per full 2-step cycle!)
    return [
        {
            "key": "C1_StalkBeacon",
            "short_label": "1. 高提灯照路猛追 (stalk_v04 · 1.05s)",
            "asset_name": "A_ChainWatcher_Chase_C1_StalkBeacon",
            "title": "方案 1 · 高提灯照路猛追（stalk_v04 · 126cm大跨步 / 右臂前抬提灯 / 左臂猛摆 · 1.05s）",
            "npz": str(UPG_ROOT / "A_stalk_beacon" / "Candidates" / "cw_chase_stalk_v04.npz"),
            "src_slice": (35, 67),   # 1.07s raw -> 1.05s @ 60fps
            "out_frames": 64,
            "loop": True,
            "root_mode": "in_place",
            "yaw_mode": "travel",
            "xy_scale": 0.28,
            "smooth_win": 5,
            "loop_blend": 10,
            "hunch_extra_deg": 3.0,
            "arm_out_l_deg": 0.0,
            "arm_out_r_deg": 0.0,
            "head_aim_up_deg": -5.0,
            "leg_splay_scale": 0.96,
            "verlet_mode": "chase_loop",
            "qa_cam": (-3.65, -3.55, 1.58),
            "qa_tgt": (-0.05, 0.0, 1.38),
            "qa_lens": 40.0,
            "qa_fracs": [0.0, 0.20, 0.40, 0.60, 0.80, 0.98],
        },
        {
            "key": "C2_StalkPower",
            "short_label": "2. 超大步幅重摆追击 (stalk_v02 · 1.08s)",
            "asset_name": "A_ChainWatcher_Chase_C2_StalkPower",
            "title": "方案 2 · 超大步幅重摆追击（stalk_v02 · 135cm最大跨步 / 左臂63cm暴摆 · 1.08s）",
            "npz": str(UPG_ROOT / "A_stalk_beacon" / "Candidates" / "cw_chase_stalk_v02.npz"),
            "src_slice": (53, 86),   # 1.10s raw -> 1.08s @ 60fps
            "out_frames": 66,
            "loop": True,
            "root_mode": "in_place",
            "yaw_mode": "travel",
            "xy_scale": 0.28,
            "smooth_win": 5,
            "loop_blend": 10,
            "hunch_extra_deg": 3.0,
            "arm_out_l_deg": 0.0,
            "arm_out_r_deg": 0.0,
            "head_aim_up_deg": -5.0,
            "leg_splay_scale": 0.96,
            "verlet_mode": "chase_loop",
            "qa_cam": (-3.65, -3.55, 1.58),
            "qa_tgt": (-0.05, 0.0, 1.38),
            "qa_lens": 40.0,
            "qa_fracs": [0.0, 0.20, 0.40, 0.60, 0.80, 0.98],
        },
        {
            "key": "C3_BruteCharge",
            "short_label": "3. 狂暴巨汉后曳冲锋 (brute_v04 · 0.95s)",
            "asset_name": "A_ChainWatcher_Chase_C3_BruteCharge",
            "title": "方案 3 · 狂暴巨汉重踏冲锋（brute_v04 · 110cm猛冲 / +12.5°前倾 / 右臂后曳重灯 · 0.95s）",
            "npz": str(UPG_ROOT / "B_brute_sprint" / "Candidates" / "cw_chase_brute_v04.npz"),
            "src_slice": (46, 67),   # 0.70s raw -> 0.95s weighted 290cm giant charge!
            "out_frames": 58,
            "loop": True,
            "root_mode": "in_place",
            "yaw_mode": "travel",
            "xy_scale": 0.28,
            "smooth_win": 5,
            "loop_blend": 9,
            "hunch_extra_deg": 2.0,
            "arm_out_l_deg": 0.0,
            "arm_out_r_deg": 2.0,
            "head_aim_up_deg": -6.0,
            "leg_splay_scale": 0.96,
            "verlet_mode": "chase_loop",
            "qa_cam": (-3.65, -3.55, 1.58),
            "qa_tgt": (-0.05, 0.0, 1.38),
            "qa_lens": 40.0,
            "qa_fracs": [0.0, 0.20, 0.40, 0.60, 0.80, 0.98],
        },
        {
            "key": "C4_PredatorHunt",
            "short_label": "4. 深俯身猎手狂追 (predator_v01 · 1.00s)",
            "asset_name": "A_ChainWatcher_Chase_C4_PredatorHunt",
            "title": "方案 4 · 极度俯身猎手狂追（predator_v01 · +18.7°猎杀前倾 / 高举提灯照猎 · 1.00s）",
            "npz": str(UPG_ROOT / "C_predator_lope" / "Candidates" / "cw_chase_predator_v01.npz"),
            "src_slice": (44, 67),   # 0.77s raw -> 1.00s commanding giant predator hunt!
            "out_frames": 61,
            "loop": True,
            "root_mode": "in_place",
            "yaw_mode": "travel",
            "xy_scale": 0.28,
            "smooth_win": 5,
            "loop_blend": 9,
            "hunch_extra_deg": 0.0,  # Already has +18.7 deg natural predatory forward lean!
            "arm_out_l_deg": 0.0,
            "arm_out_r_deg": 0.0,
            "head_aim_up_deg": -8.0,
            "leg_splay_scale": 0.96,
            "verlet_mode": "chase_loop",
            "qa_cam": (-3.65, -3.55, 1.58),
            "qa_tgt": (-0.05, 0.0, 1.38),
            "qa_lens": 40.0,
            "qa_fracs": [0.0, 0.20, 0.40, 0.60, 0.80, 0.98],
        },
    ]


def stitch_sheet_and_gif(manifest_path: Path):
    from PIL import Image, ImageDraw, ImageFont

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    rows = data["strips"]
    tw, th = 360, 360
    hdr_h = 30
    pad = 8
    ncols = 6
    W = ncols * tw + (ncols + 1) * pad
    H = len(rows) * (th + hdr_h + pad) + pad + 44
    canvas = Image.new("RGB", (W, H), (12, 15, 20))
    draw = ImageDraw.Draw(canvas)
    try:
        font_b = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 20)
        font_s = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 15)
    except Exception:
        font_b = font_s = ImageFont.load_default()

    draw.text(
        (pad, 11),
        "提灯观者 / 无眼观者 Chase 追击升级 4 选 1 实模验收板（Colab HY-Motion × 480Hz 170kg 6链重灯笼物理 · 60fps 贴地循环）",
        fill=(232, 244, 255), font=font_b,
    )
    y = 46
    for row in rows:
        draw.text((pad, y + 3), row["title"], fill=(125, 224, 255), font=font_s)
        y += hdr_h
        for c, (lbl, img_p) in enumerate(row["tiles"]):
            x = pad + c * (tw + pad)
            im = Image.open(img_p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            canvas.paste(im, (x, y))
            draw.rectangle((x, y, x + 140, y + 22), fill=(10, 14, 18))
            draw.text((x + 6, y + 2), lbl, fill=(235, 242, 248), font=font_s)
        y += th + pad

    out_png = REV_DIR / "Sheet_ChainWatcher_ColabChase_Top4_MeshQA.png"
    canvas.save(str(out_png))
    print(f"[STITCHED 24-TILE SHEET] {out_png}", flush=True)

    gif_rows = data.get("gif_clips", [])
    if len(gif_rows) == 4:
        gw, gh = 360, 360
        n_frames = len(gif_rows[0]["frames"])
        gif_imgs = []
        for fi in range(n_frames):
            im = Image.new("RGB", (gw * 2 + 12, gh * 2 + 54), (12, 15, 20))
            gd = ImageDraw.Draw(im)
            gd.text((8, 6), f"ChainWatcher Colab 追击候选 4 选 1 真实倍速实模对比（t={fi*0.08:.2f}s · 480Hz 6链重灯笼）", fill=(232, 244, 255), font=font_s)
            for idx, clip in enumerate(gif_rows):
                r, c = idx // 2, idx % 2
                x = 4 + c * (gw + 4)
                y0 = 32 + r * (gh + 10)
                tile = Image.open(clip["frames"][fi]).convert("RGB").resize((gw, gh), Image.Resampling.LANCZOS)
                im.paste(tile, (x, y0))
                gd.rectangle((x, y0, x + 285, y0 + 24), fill=(10, 16, 22))
                gd.text((x + 6, y0 + 3), clip["short_label"], fill=(125, 235, 255), font=font_s)
            gif_imgs.append(im)
        out_gif = REV_DIR / "PREVIEW_ChainWatcher_ColabChase_Top4_Mesh.gif"
        gif_imgs[0].save(str(out_gif), save_all=True, append_images=gif_imgs[1:], duration=80, loop=0)
        print(f"[2x2 REAL-TIME LIVE MESH GIF] {out_gif} ({len(gif_imgs)} frames @ 12.5fps)", flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--stitch", action="store_true")
    args = ap.parse_args(argv)

    REV_DIR.mkdir(parents=True, exist_ok=True)
    MASTERS_DIR.mkdir(parents=True, exist_ok=True)
    manifest_path = REV_DIR / "mesh_qa_top4_manifest.json"
    if args.stitch:
        stitch_sheet_and_gif(manifest_path)
        return

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    for o in bpy.data.objects:
        if "LoinclothProxy" in o.name:
            o.hide_render = True
            o.hide_viewport = True

    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body_obj = bpy.data.objects.get("Mesh_ChainWatcher_Body") or max(
        (o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices)
    )
    foot_vert_indices = [v.index for v in body_obj.data.vertices if v.co.z < 0.25]
    tpose_rot, rest_pos, scale_ratio = s4.compute_tpose_calibration(arm)
    rest_rot = {b.name: (arm.matrix_world @ arm.pose.bones[b.name].matrix).to_3x3().normalized() for b in arm.pose.bones}

    bone_rest_dir: Dict[str, Vector] = {}
    bone_rest_len: Dict[str, float] = {}
    for db in arm.data.bones:
        hw = arm.matrix_world @ db.head_local
        tw = arm.matrix_world @ db.tail_local
        v = tw - hw
        bone_rest_len[db.name] = max(0.05, float(v.length))
        bone_rest_dir[db.name] = v.normalized() if v.length > 1e-6 else Vector((0, 0, -1))

    # Redirect s4.MASTERS_DIR so build_clip writes cleanly into ColabChaseUpgrade_20261218/Masters!
    s4.MASTERS_DIR = MASTERS_DIR
    cam_o = s4.setup_qa_cycles_renderer()
    scene = bpy.context.scene
    TILES_DIR.mkdir(parents=True, exist_ok=True)
    GIF_DIR.mkdir(parents=True, exist_ok=True)

    reports = []
    strips = []
    gif_clips = []

    for spec in get_top4_specs():
        rep, _f0 = s4.build_clip(
            arm, body_obj, foot_vert_indices, tpose_rot, rest_rot, rest_pos, scale_ratio, dict(spec), None
        )
        out_T = int(rep["frames"])
        disabled_m = []
        for obj in bpy.context.scene.objects:
            if obj.type != "ARMATURE":
                for m in getattr(obj, "modifiers", []):
                    if m.show_viewport:
                        m.show_viewport = False
                        disabled_m.append(m)
        reach_cm = s10.bake_6chain_verlet_physics(
            arm, rest_rot, bone_rest_dir, bone_rest_len, out_T,
            mode="chase_loop", settle_start=None, whip_env=np.ones(out_T), cyclic=True,
        )
        for m in disabled_m:
            m.show_viewport = True

        out_fbx = Path(rep["fbx_path"])
        s10.export_armature_fbx(arm, out_fbx)
        rep["peak_lantern_reach_cm"] = round(reach_cm, 1)
        print(f"  [CHASE+480Hz] {out_fbx.name}: {out_T}f ({rep['duration_s']}s), reach={reach_cm:.1f}cm, ground_err={rep['ground_err_cm_samples']}", flush=True)
        reports.append(rep)

        # Render 6-tile Cycles OptiX strip
        cam_o.location = Vector(spec["qa_cam"])
        cam_o.data.lens = float(spec["qa_lens"])
        direction = Vector(spec["qa_tgt"]) - cam_o.location
        cam_o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.render.resolution_x = 384
        scene.render.resolution_y = 384
        scene.cycles.samples = 16

        tiles = []
        for frac in spec["qa_fracs"]:
            fi = max(1, min(out_T, int(round(1 + frac * (out_T - 1)))))
            scene.frame_set(fi)
            bpy.context.view_layer.update()
            t_sec = (fi - 1) / float(FPS)
            out_tile = TILES_DIR / f"{spec['key']}_f{fi:03d}.png"
            scene.render.filepath = str(out_tile)
            bpy.ops.render.render(write_still=True)
            tiles.append((f"{int(round(frac*100))}% ({t_sec:.2f}s)", str(out_tile)))
        strips.append({"key": spec["key"], "asset_name": spec["asset_name"], "title": spec["title"], "tiles": tiles})

        # Render 30-frame real-time looping GIF frames (12.5fps -> 2.40s master clock = ~2.3 full stride cycles!)
        scene.render.resolution_x = 320
        scene.render.resolution_y = 320
        scene.cycles.samples = 12
        dur_s = max(0.2, (out_T - 1) / float(FPS))
        gframes = []
        for gi in range(30):
            t_real = (gi * 0.08) % dur_s
            fi = max(1, min(out_T, int(round(1 + t_real * FPS))))
            scene.frame_set(fi)
            bpy.context.view_layer.update()
            gf_path = GIF_DIR / f"{spec['key']}_g{gi:02d}.png"
            scene.render.filepath = str(gf_path)
            bpy.ops.render.render(write_still=True)
            gframes.append(str(gf_path))
        gif_clips.append({"key": spec["key"], "short_label": spec["short_label"], "frames": gframes})

    manifest_path.write_text(
        json.dumps({"reports": reports, "strips": strips, "gif_clips": gif_clips}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[DONE BLENDER] manifest={manifest_path}", flush=True)


if __name__ == "__main__":
    main()
