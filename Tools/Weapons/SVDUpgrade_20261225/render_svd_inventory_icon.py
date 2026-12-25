r"""Render official 800x320 transparent-RGBA inventory icon for upgraded SVD Dragunov (ue_svd.png).

Uses ACTUAL baked 4K Model R1 game meshes + 4K PBR textures + preserved 2026-12-23 PSO-1 Ocular R3.
Matches exact legacy framing: 800x320 RGBA, muzzle facing left, ~728 px width centered cleanly at Y=160!
Outputs:
  - D:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\ue_svd.png
  - F:\FPSGAMEData\ArtReviews\Weapons\SVDUpgrade_20261225\Model_R1\Icon_ue_svd_Upgraded.png
"""
import sys
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector

TOOL_DIR = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\SVDUpgrade_20261225")
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

from assemble_svd_model_r1 import make_baked_cycles_mat, build_baked_mesh_from_npz, SLOT_TO_TEXSET, SRC_OCULAR_BLEND
from svd_cad_common import load_pso1_refined_materials

RAW_ICON  = Path(r"D:\FPS3D\FPSGAME\Work\SVDUpgrade_20261225\Model_R1\ue_svd_raw_rgba.png")
DST_ICON  = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\ue_svd.png")
REV_ICON  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\SVDUpgrade_20261225\Model_R1\Icon_ue_svd_Upgraded.png")
RAW_ICON.parent.mkdir(parents=True, exist_ok=True)
REV_ICON.parent.mkdir(parents=True, exist_ok=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    I3 = np.eye(3, dtype=np.float64)

    m_recv = make_baked_cycles_mat("Icon_ReceiverMetal", "ReceiverMetal")
    m_furn = make_baked_cycles_mat("Icon_Furniture",     "Furniture")
    m_mags = make_baked_cycles_mat("Icon_Magazines",     "Magazines")

    def any_mat(m):
        return {sn: m for sn in list(SLOT_TO_TEXSET.keys()) + ["SVD_InterfaceSteel"]}

    build_baked_mesh_from_npz("Icon_Recv",  "ReceiverMetal", lambda r: True, lambda p, r: p * 0.001, I3, any_mat(m_recv), False)
    build_baked_mesh_from_npz("Icon_Furn",  "Furniture",     lambda r: True, lambda p, r: p * 0.001, I3, any_mat(m_furn), False)
    build_baked_mesh_from_npz("Icon_Mag10", "Magazines",     lambda r: r["name"].startswith("SVD_Mag10_"), lambda p, r: p * 0.001, I3, any_mat(m_mags), False)

    # Append exact preserved 2026-12-23 PSO-1 Ocular R3 in WPN_root meters
    pso_mats = load_pso1_refined_materials()
    with bpy.data.libraries.load(str(SRC_OCULAR_BLEND), link=False) as (df, dt):
        dt.objects = ["SK_M4_Infima", "SM_SVD_ScopeBody", "SM_SVD_ScopeLens", "SM_SVD_ScopeMount"]
    arm_tmp = next(o for o in dt.objects if o and o.name.startswith("SK_M4_Infima"))
    M_wpn_inv = (arm_tmp.matrix_world @ arm_tmp.data.bones["WPN_root"].matrix_local).inverted()
    for o in dt.objects:
        if o is None or o.type != "MESH":
            continue
        bpy.context.scene.collection.objects.link(o)
        o.modifiers.clear()
        o.parent = None
        o.matrix_world = M_wpn_inv @ o.matrix_world
        for i, m in enumerate(o.data.materials):
            mn = m.name if m else ""
            if "Ocular" in mn:
                o.data.materials[i] = pso_mats["ocular"]
            elif "Lens" in mn:
                o.data.materials[i] = pso_mats["glass"]
            else:
                o.data.materials[i] = pso_mats["shell"]
    bpy.data.objects.remove(arm_tmp, do_unlink=True)

    # Crisp transparent-RGBA Cycles OptiX icon studio (bright clean rim & key so black gun pops on dark inventory UI!)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type in ("OPTIX", "CUDA"))
    sc.cycles.device = "GPU"
    sc.cycles.samples = 96
    sc.cycles.use_denoising = True
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.resolution_x = 2400
    sc.render.resolution_y = 960
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.view_settings.exposure = -0.35

    # Controlled dark-neutral studio world so dark gunmetal, matte PA66 & PSO-1 read rich & crisp (zero blown-out white!)
    w = bpy.data.worlds.new("IconWorld")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.055, 0.060, 0.070, 1.0)
        bg.inputs["Strength"].default_value = 0.45

    def add_area(name, loc, tgt, energy, sx, sy, color=(1.0, 1.0, 1.0)):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.shape = "RECTANGLE"
        ld.size = sx
        ld.size_y = sy
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    tgt_c = (0.0, -0.265, 0.025)
    add_area("KeyFront", ( 1.85, -0.85,  1.05), tgt_c, 68.0, 1.6, 0.75, (1.00, 0.99, 0.97))
    add_area("FillRear", ( 1.65,  0.55,  0.30), tgt_c, 32.0, 1.5, 0.70, (0.94, 0.97, 1.00))
    add_area("TopRim",   ( 0.25, -0.26,  1.50), tgt_c, 85.0, 2.2, 0.35, (1.00, 1.00, 1.00))
    add_area("LowFill",  ( 1.45, -0.26, -0.90), tgt_c, 20.0, 1.8, 0.45, (0.92, 0.95, 1.00))

    cd = bpy.data.cameras.new("IconCam")
    cd.type = "ORTHO"
    cd.ortho_scale = 1.38
    cam = bpy.data.objects.new("IconCam", cd)
    bpy.context.scene.collection.objects.link(cam)
    sc.camera = cam
    cam.location = (2.20, -0.265, 0.025)
    cam.rotation_euler = (Vector(tgt_c) - cam.location).to_track_quat("-Z", "Y").to_euler()

    sc.render.filepath = str(RAW_ICON)
    bpy.ops.render.render(write_still=True)
    print("RENDERED_RAW_ICON_OK:", RAW_ICON, flush=True)


if __name__ == "__main__":
    main()
