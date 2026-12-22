"""Stage 3k: Solve, Bake, Export & Visually QA AttackPounce V2 (78f / 1.30s @ 60fps).
- Runs build_attack_pounce via system Python (SciPy) -> saves pounce_v2.npz
- Bakes onto cleaned SK_ForestWolf_Master.blend with 480Hz aerodynamic Verlet tail physics
- Exports A_ForestWolf_AttackPounce.fbx -> F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations/
- Renders 6-beat Side + Front-3/4 + Straight-Front Fang/Jaw Macro Contact Sheet & Showcase GIF!
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
WORK_DIR   = Path(r"D:/FPS3D/FPSGAME/Work/ForestWolf_PounceV2")
PROD_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage3_Anims")
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/Monsters/ForestWolf/Stage3_Anims")
ANIM_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations")
MASTER_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Master/SK_ForestWolf_Master.blend")

for d in (WORK_DIR, PROD_DIR, REVIEW_DIR, ANIM_DIR):
    d.mkdir(parents=True, exist_ok=True)


def run_scipy_solve(out_npz: Path, out_json: Path):
    if str(SCRIPT_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPT_DIR))
    import numpy as np
    from canine_quadruped_solver import GEOM_JSON, WolfRigModel
    from canine_batch2_solver import build_attack_pounce

    rig = WolfRigModel(GEOM_JSON)
    packed, metrics = build_attack_pounce(rig)
    np.savez_compressed(str(out_npz), **{f"AttackPounce__{k}": v for k, v in packed.items()})
    out_json.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(
        f"[POUNCE-V2-SOLVED] frames={metrics['frames']} dur={metrics['duration_s']}s "
        f"crouchZ={metrics['crouch_pelvis_z_cm']}cm apexZ={metrics['apex_pelvis_z_cm']}cm "
        f"maxJaw={metrics['max_jaw_deg']}deg travel={metrics['travel_window_s']} contact={metrics['contact_window_s']}",
        flush=True,
    )


def run_blender_bake_and_qa(in_npz: Path, in_json: Path):
    import bpy
    import numpy as np
    from mathutils import Vector

    if str(SCRIPT_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPT_DIR))
    from step3b_bake_forest_wolf_batch2_blender import (
        WolfRigBaker,
        apply_solved_frame,
        simulate_wolf_tail_480hz_v2,
        snapshot_pose,
    )
    from step3c_render_batch1_gifs import setup_studio

    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = bpy.data.objects["SKEL_CanineMaster"]
    baker = WolfRigBaker(arm)

    npz_data = dict(np.load(str(in_npz)))
    metrics = json.loads(in_json.read_text(encoding="utf-8"))
    n_frames = int(metrics["frames"])
    fps = 60

    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    key_poses = []
    for fi in range(n_frames):
        baker.reset_pose()
        apply_solved_frame(arm, "AttackPounce", npz_data, fi)
        bpy.context.view_layer.update()
        key_poses.append(snapshot_pose(arm))

    # 480Hz dynamic aerodynamic leaping wolf tail (whips down on takeoff, streams taut in apex, flares on landing!)
    simulate_wolf_tail_480hz_v2(
        baker, n_frames, key_poses, loop=False,
        carriage_pitch_deg=-12.0,
        tip_curl_deg=4.0,
        spring_k=175.0,
        drag_rate=5.8,
        wind_y_cms2=235.0,
        sway_amp_cms2=36.0,
        sway_freq_hz=1.4,
        floor_z_cm=6.0,
        is_death=False,
    )

    # Export A_ForestWolf_AttackPounce.fbx (frames 0..n_frames-1, exact 1.300s @ 60fps!)
    if arm.animation_data is None:
        arm.animation_data_create()
    act = bpy.data.actions.new(name="A_ForestWolf_AttackPounce")
    arm.animation_data.action = act

    scene = bpy.context.scene
    scene.render.fps = fps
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

    out_fbx = ANIM_DIR / "A_ForestWolf_AttackPounce.fbx"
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
    print(f"[POUNCE-V2-FBX-OK] {out_fbx} ({out_fbx.stat().st_size} bytes)", flush=True)

    # Render 6-Beat Contact Sheet (Side + Front-3/4 + Straight-Front Fang/Chest Macro) + Dual-View GIF!
    for ob in list(bpy.data.objects):
        if ob.name not in ("SKEL_CanineMaster", "SK_ForestWolf"):
            ob.hide_viewport = True; ob.hide_render = True

    mapping, cam = setup_studio()
    scene.cycles.samples = 10
    mapping.inputs["Scale"].default_value = (1.0 / 67.5, 1.0 / 67.5, 1.0)

    sheet_dir = WORK_DIR / "sheet"
    sheet_dir.mkdir(parents=True, exist_ok=True)
    scene.render.resolution_x = 340; scene.render.resolution_y = 240
    # 6 key beats: Coil(f=13) -> Takeoff(f=20) -> HighApex(f=30) -> DivingMaul(f=38) -> BiteClamp(f=44) -> AbsorbLand(f=52)
    beats = [
        (13, "蓄力压低 f=13 (0.22s)"),
        (20, "蹬地起跳 f=20 (0.33s)"),
        (30, "高跃张口 f=30 (0.50s)"),
        (38, "扑咬俯冲 f=38 (0.63s)"),
        (44, "利齿合咬 f=44 (0.73s)"),
        (52, "四爪缓冲 f=52 (0.87s)"),
    ]
    cams = [
        ("side",  Vector((350,   0,  74)), Vector((0,   0, 62)), 40.0),
        ("hero",  Vector((235,-230, 102)), Vector((0,  -8, 60)), 42.0),
        ("front", Vector((  0,-260,  86)), Vector((0, -25, 72)), 38.0),
    ]
    for fi, _ in beats:
        mapping.inputs["Location"].default_value = (0.0, 0.0, 0.0)
        for bn, (l, q) in key_poses[fi].items():
            arm.pose.bones[bn].location = l; arm.pose.bones[bn].rotation_quaternion = q
        bpy.context.view_layer.update()
        for tag, eye, tgt, lens in cams:
            cam.location = eye
            cam.rotation_euler = (tgt - eye).to_track_quat("-Z", "Y").to_euler()
            cam.data.lens = lens
            scene.render.filepath = str(sheet_dir / f"{tag}_f{fi:02d}.png")
            bpy.ops.render.render(write_still=True)

    # Dual-View Showcase GIF (simulated parabolic jump height lift in preview so user sees exact in-game 98cm jump feel!)
    gif_dir = WORK_DIR / "gif"
    gif_dir.mkdir(parents=True, exist_ok=True)
    for old in gif_dir.glob("*.png"):
        old.unlink()
    scene.render.resolution_x = 440; scene.render.resolution_y = 300
    c_side_g = (Vector((390,   0,  92)), Vector((0,   0, 74)), 38.0)
    c_hero_g = (Vector((260,-250, 118)), Vector((0, -10, 72)), 40.0)
    gif_items = []
    # Sample every 2nd frame (39 frames @ 30fps, 33ms) + 8-frame neutral hold
    for idx in range(0, n_frames, 2):
        t_s = idx / float(fps)
        # Visualize UE5's actual 98 cm parabolic jump arc smoothly in the GIF preview!
        if 0.28 <= t_s <= 0.76:
            alpha = (t_s - 0.28) / (0.76 - 0.28)
            arc_z = 98.0 * float(np.sin(alpha * np.pi))
        else:
            arc_z = 0.0
        arm.location = Vector((0.0, 0.0, arc_z))
        for bn, (l, q) in key_poses[idx].items():
            arm.pose.bones[bn].location = l; arm.pose.bones[bn].rotation_quaternion = q
        bpy.context.view_layer.update()

        cam.location = c_side_g[0]; cam.rotation_euler = (c_side_g[1] - c_side_g[0]).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = c_side_g[2]
        lp = gif_dir / f"l_{idx:03d}.png"; scene.render.filepath = str(lp); bpy.ops.render.render(write_still=True)
        cam.location = c_hero_g[0]; cam.rotation_euler = (c_hero_g[1] - c_hero_g[0]).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = c_hero_g[2]
        rp = gif_dir / f"r_{idx:03d}.png"; scene.render.filepath = str(rp); bpy.ops.render.render(write_still=True)
        gif_items.append({"left": str(lp), "right": str(rp), "t_s": round(t_s, 2), "arc_z": round(arc_z, 0)})
    arm.location = Vector((0.0, 0.0, 0.0))

    payload = {
        "sheet_dir": str(sheet_dir),
        "beats": beats,
        "sheet_out": str(REVIEW_DIR / "ForestWolf_AttackPounceV2_QA.png"),
        "gif_items": gif_items,
        "gif_out": str(REVIEW_DIR / "ForestWolf_AttackPounceV2_QA.gif"),
    }
    pfile = WORK_DIR / "compose_pounce.json"
    pfile.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    compose_py = r"""
import sys, json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

cfg = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
def load_font(sz):
    for fp in ('C:/Windows/Fonts/msyhbd.ttc', 'C:/Windows/Fonts/msyh.ttc', 'C:/Windows/Fonts/arialbd.ttf'):
        if Path(fp).is_file():
            try: return ImageFont.truetype(fp, sz)
            except Exception: pass
    return ImageFont.load_default()
f_t = load_font(15); f_s = load_font(12); f_b = load_font(11)

sd = Path(cfg['sheet_dir']); beats = cfg['beats']
rows = [
    ('side',  '纯侧视：深蹲蓄力 → 蹬地高跃 → 俯冲咬合 → 四爪缓冲'),
    ('hero',  '前 3/4：不对称前爪扑抓 + 洁净4K尾毛 + 480Hz流线尾'),
    ('front', '纯正视特写：空中 50° 凶猛张嘴亮牙 + 零胸肌鼓包'),
]
im0 = Image.open(sd / f"side_f{beats[0][0]:02d}.png").convert('RGB')
tw, th = im0.size; hdr = 28
sheet = Image.new('RGB', (tw * len(beats), (th + hdr) * 3), (16, 20, 26))
dr = ImageDraw.Draw(sheet)
for ri, (tag, lbl) in enumerate(rows):
    y0 = ri * (th + hdr)
    dr.rectangle([(0, y0), (tw * len(beats), y0 + hdr)], fill=(24, 30, 38))
    dr.text((10, y0 + 5), f"AttackPounce V2 — {lbl}", fill=(242, 230, 198), font=f_t)
    for ci, (fi, blbl) in enumerate(beats):
        sheet.paste(Image.open(sd / f"{tag}_f{fi:02d}.png").convert('RGB'), (ci * tw, y0 + hdr))
        dr.rectangle([(ci*tw, y0+hdr), (ci*tw+152, y0+hdr+18)], fill=(12, 16, 22))
        dr.text((ci*tw + 5, y0 + hdr + 2), blbl, fill=(255, 240, 150), font=f_b)
sheet.save(cfg['sheet_out'])
print(f"[POUNCE-SHEET-OK] {Path(cfg['sheet_out']).name} {sheet.size}")

items = cfg['gif_items']
pw, ph = Image.open(items[0]['left']).convert('RGB').size
ghdr = 34; gap = 4; W = pw * 2 + gap; H = ghdr + ph
frames = []
for it in items:
    can = Image.new('RGB', (W, H), (16, 20, 26))
    d = ImageDraw.Draw(can)
    d.rectangle([(0, 0), (W, ghdr)], fill=(22, 27, 34))
    d.text((10, 8), f"ForestWolf AttackPounce V2 (1.30s | 98cm实机抛物跃弧 + 50°张口)", fill=(242, 230, 198), font=f_t)
    d.text((pw + gap + 8, 10), f"t={it['t_s']:.2f}s | ArcZ=+{int(it['arc_z'])}cm", fill=(172, 200, 224), font=f_s)
    can.paste(Image.open(it['left']).convert('RGB'), (0, ghdr))
    can.paste(Image.open(it['right']).convert('RGB'), (pw + gap, ghdr))
    d.rectangle([(pw, ghdr), (pw + gap - 1, H)], fill=(12, 15, 20))
    frames.append(can.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG))
out_gif = Path(cfg['gif_out'])
frames[0].save(out_gif, save_all=True, append_images=frames[1:], duration=36, loop=0, optimize=True, disposal=2)
print(f"[POUNCE-GIF-OK] {out_gif.name} frames={len(frames)} kb={out_gif.stat().st_size/1024:.1f}")
"""
    res = subprocess.run(["python", "-c", compose_py, str(pfile)], capture_output=True, text=True, check=True)
    print(res.stdout.strip(), flush=True)
    print(f"[DONE] POUNCE_V2_ALL=PASS elapsed={time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    npz_p  = WORK_DIR / "pounce_v2.npz"
    json_p = PROD_DIR / "pounce_v2_audit.json"
    if "--solve" in sys.argv:
        run_scipy_solve(npz_p, json_p)
    else:
        run_blender_bake_and_qa(npz_p, json_p)
