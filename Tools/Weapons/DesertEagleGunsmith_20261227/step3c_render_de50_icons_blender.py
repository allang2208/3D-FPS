r"""Step 3C — CPU Cycles 4K PBR Photoreal Gunsmith Icon Renderer for Desert Eagle Grip Surfaces (3 variants)."""
import json
import math
import sys
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector

GRIP_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
sys.path.insert(0, str(GRIP_TOOLS))

from cad_grip_core import GripFrame
import step4a_render_icons_blender as irender

ROOT_SRC  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleGunsmith_20261227")
REF_DIR   = ROOT_SRC / "RefTruth"
MODEL_DIR = ROOT_SRC / "Model_R1" / "GripSurface"
RAW_DIR   = MODEL_DIR / "IconsRaw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

frame_dict = json.loads((REF_DIR / "de50_grip_frame_175.json").read_text(encoding="utf-8"))
fr = GripFrame(frame_dict)

irender.setup_studio_scene()
obj = irender.load_lp_bin_to_blender(MODEL_DIR / "de50_lp.bin", "DE50_GripIcon")

# Compute grip center in Blender-mm
verts_w = np.array([[v.co.x, v.co.y, v.co.z] for v in obj.data.vertices], dtype=np.float64)
ctr = Vector(verts_w.mean(axis=0).tolist())

# Hero 3/4 studio camera viewing Right panel + Frontstrap bevel cleanly (same framing convention as M1911/G18/PV2011!)
e_s = Vector(fr.e_side.tolist()).normalized()
e_f = Vector(fr.e_fwd.tolist()).normalized()
e_u = Vector(fr.e_up.tolist()).normalized()

cam_dir = (e_s * 0.88 + e_f * 0.42 + e_u * 0.14).normalized()
cam_pos = ctr + cam_dir * 215.0
cam_d = bpy.data.cameras.new("IconCam")
cam_d.lens = 78.0
cam_d.clip_start = 1.0
cam_d.clip_end = 5000.0
cam_o = bpy.data.objects.new("IconCam", cam_d)
bpy.context.collection.objects.link(cam_o)
cam_o.location = cam_pos
cam_o.rotation_euler = (ctr - cam_pos).to_track_quat("-Z", "Y").to_euler()
bpy.context.scene.camera = cam_o

# Balanced 3-point studio area lighting (mm scene scale -> 1e4 energy factor)
irender.add_area_light("Key",  ctr + (e_s * 160 + e_f * 150 + e_u * 140), ctr, 32.0e4, 160.0, 160.0, (1.00, 0.97, 0.93))
irender.add_area_light("Fill", ctr + (e_s * 180 - e_f * 140 + e_u *  40), ctr, 18.0e4, 200.0, 200.0, (0.86, 0.92, 1.00))
irender.add_area_light("Rim",  ctr + (-e_s * 80 + e_f * 180 + e_u * 160), ctr, 26.0e4, 140.0, 140.0, (0.94, 0.97, 1.00))

for pat_id, suf in [
    ("pistol_grip_granular", "Granular"),
    ("pistol_grip_diamond",  "Diamond"),
    ("pistol_grip_quickdot", "QuickDot"),
]:
    prefix = f"DE50_Grip_{suf}_V2"
    mat = irender.build_pbr_material(f"MAT_{prefix}", MODEL_DIR / "Textures" / suf, prefix)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    out_png = RAW_DIR / f"ue_desert_eagle_reargrip_{pat_id}.png"
    bpy.context.scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    print(f"ICON_RENDERED -> {out_png}", flush=True)

print("STEP3C_DE50_ICONS_RENDERED_OK")
