"""Phase 2b & 2c (Blender 5.1 Cycles OPTIX):
1. Render 1024x1024 ColdSteel Legendary Slot Icon for '星蚀·月晶纹'.
2. Build & export 6 clean 3D VFX Static Meshes (cm scale) for Crystal Dagger Astral Eclipse.
3. Render visual QA sheet showing all 6 blades, 4x macros, UI icon, and 6 VFX meshes.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

V4_DIR = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\MeleeUniversalRunesV4_20261208")
if str(V4_DIR) not in sys.path:
    sys.path.insert(0, str(V4_DIR))

import author_icons_v4 as v4_icon  # noqa: E402
import render_qa_v4 as v4_qa  # noqa: E402

AUDIT_PATH = Path(r"F:\FPSGAMEData\ArtProduction\MeleeUniversalRunesV2_20261208\live_audit.json")
V2_CACHE = Path(r"F:\FPSGAMEData\ArtProduction\MeleeUniversalRunesV2_20261208\MeshCache")
BC_DIR = V2_CACHE / "BaseColor"
OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\CrystalDaggerAstralEclipse_20261208")
BAKE_DIR = OUT_ROOT / "BakedMaps"
VFX_DIR = OUT_ROOT / "VFXMeshes"
ICON_PROD = OUT_ROOT / "Icons"
ICON_RUNTIME = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\AttachmentIcons20260913")
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\CrystalDaggerAstralEclipse_20261208")
TILES_DIR = REVIEW_DIR / "_tiles"

for d in (VFX_DIR, ICON_PROD, ICON_RUNTIME, REVIEW_DIR, TILES_DIR):
    d.mkdir(parents=True, exist_ok=True)

ICON_NAME = "ue_crystal_dagger_blade_2_crystal_rune_astral_eclipse.png"

BLADE_TO_STEM = {
    "factory": "T_CD_AstralEclipse_Factory",
    "swift_blade": "T_CD_AstralEclipse_Swift",
    "heavy_back_blade": "T_CD_AstralEclipse_HeavyBack",
    "folded_balanced_blade": "T_CD_AstralEclipse_FoldedBalanced",
    "crescent_recurve_blade": "T_CD_AstralEclipse_CrescentRecurve",
    "crystal_strata_blade": "T_CD_AstralEclipse_CrystalStrata",
}


# ---------------------------------------------------------------------------
# 1. ColdSteel Legendary UI Icon (1024x1024)
# ---------------------------------------------------------------------------

def render_astral_eclipse_icon(out_png: Path):
    v4_icon.setup_scene()
    sc = bpy.context.scene

    mat_plat = v4_icon.make_pbr_mat("PlatIcon", (0.90, 0.93, 0.98), metal=0.96, rough=0.18, ao_dark=0.22)
    mat_gold_rim = v4_icon.make_pbr_mat("LegendGold", (0.76, 0.56, 0.22), metal=0.92, rough=0.26, ao_dark=0.30)
    mat_bowl = v4_icon.make_pbr_mat("IndigoBowl", (0.015, 0.018, 0.048), metal=0.30, rough=0.58, ao_dark=0.40)
    mat_violet_gem = v4_icon.make_pbr_mat(
        "VioletCrystal", (0.22, 0.30, 0.96), metal=0.05, rough=0.12, em_col=(0.34, 0.28, 1.00), em_str=1.35
    )
    mat_cyan_gem = v4_icon.make_pbr_mat(
        "CyanCrystal", (0.50, 0.92, 1.00), metal=0.04, rough=0.08, em_col=(0.45, 0.92, 1.00), em_str=2.10
    )

    v4_icon.add_bowl_and_bezel(sc, mat_gold_rim, mat_bowl, None)

    # Outer platinum crescent moon sweeping the left side, echoing Concept Bottom-Right icon
    bm_m = bmesh.new()
    n_arc = 72
    cx_m, cy_m = -0.05, 0.0
    r_arc = 0.42
    prof_v = (-1.0, -0.72, 0.0, 0.72, 1.0)
    prof_z = (-0.04, 0.055, 0.095, 0.055, -0.04)
    rings = []
    for k in range(n_arc):
        u = k / float(n_arc - 1)
        th = math.radians(66.0) + u * math.radians(228.0)
        taper = math.sin(u * math.pi) ** 0.75
        hw = 0.014 + 0.135 * taper
        # Crescent outer profile pushes slightly outward near center
        px = cx_m + math.cos(th) * r_arc
        py = cy_m + math.sin(th) * r_arc
        nx, ny = math.cos(th), math.sin(th)
        row = []
        for pv, pz in zip(prof_v, prof_z):
            row.append(bm_m.verts.new((px + nx * pv * hw, py + ny * pv * hw, pz * (0.45 + 0.55 * taper))))
        rings.append(row)
    for k in range(n_arc - 1):
        for j in range(len(prof_v) - 1):
            f = bm_m.faces.new((rings[k][j], rings[k][j + 1], rings[k + 1][j + 1], rings[k + 1][j]))
            f.smooth = True
    bm_m.normal_update()
    sharp = [e for e in bm_m.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(32.0)]
    if sharp:
        bmesh.ops.split_edges(bm_m, edges=sharp)
    bm_m.normal_update()
    me_m = bpy.data.meshes.new("CrescentMoonIcon")
    bm_m.to_mesh(me_m)
    bm_m.free()
    obj_m = bpy.data.objects.new("CrescentMoonIcon", me_m)
    obj_m.data.materials.append(mat_plat)
    sc.collection.objects.link(obj_m)

    # Multi-faceted 8-pointed Astral Star Prism nestled cleanly inside the crescent at (+0.135, 0)
    bm_s = bmesh.new()
    cx_s, cy_s = 0.135, 0.0
    n_pts = 16
    r_out_pts = []
    r_mid_pts = []
    r_in_pts = []
    for k in range(n_pts):
        th = (k / float(n_pts)) * 2.0 * math.pi + math.pi * 0.5
        if k % 2 == 0:
            r = 0.375 if (k % 4 == 0) else 0.275
        else:
            r = 0.115
        c_th, s_th = math.cos(th), math.sin(th)
        r_out_pts.append(bm_s.verts.new((cx_s + c_th * r * 1.10, cy_s + s_th * r * 1.10, 0.005)))
        r_mid_pts.append(bm_s.verts.new((cx_s + c_th * r * 0.90, cy_s + s_th * r * 0.90, 0.055)))
        r_in_pts.append(bm_s.verts.new((cx_s + c_th * r * 0.48, cy_s + s_th * r * 0.48, 0.098)))
    v_top = bm_s.verts.new((cx_s, cy_s, 0.135))

    for k in range(n_pts):
        k2 = (k + 1) % n_pts
        f0 = bm_s.faces.new((r_out_pts[k], r_out_pts[k2], r_mid_pts[k2], r_mid_pts[k]))
        f0.smooth = False
        f0.material_index = 0  # plat bezel
        f1 = bm_s.faces.new((r_mid_pts[k], r_mid_pts[k2], r_in_pts[k2], r_in_pts[k]))
        f1.smooth = False
        f1.material_index = 1  # violet prism shoulder
        f2 = bm_s.faces.new((r_in_pts[k], r_in_pts[k2], v_top))
        f2.smooth = False
        f2.material_index = 2  # cyan radiant core

    bm_s.normal_update()
    me_s = bpy.data.meshes.new("AstralStarIcon")
    bm_s.to_mesh(me_s)
    bm_s.free()
    obj_s = bpy.data.objects.new("AstralStarIcon", me_s)
    obj_s.data.materials.append(mat_plat)
    obj_s.data.materials.append(mat_violet_gem)
    obj_s.data.materials.append(mat_cyan_gem)
    sc.collection.objects.link(obj_s)

    raw_tmp = out_png.parent / "_tmp_astral_icon_raw.png"
    sc.render.filepath = str(raw_tmp)
    bpy.ops.render.render(write_still=True)

    # Composite inside riveted ColdSteel square frame with subtle Legendary violet-gold inner tint
    frame_img = bpy.data.images.load(str(v4_icon.FRAME_SRC))
    fw, fh = frame_img.size
    frame_px = np.empty(fw * fh * 4, dtype=np.float32)
    frame_img.pixels.foreach_get(frame_px)
    frame_px = frame_px.reshape((fh, fw, 4))

    r_img = bpy.data.images.load(str(raw_tmp))
    r_px = np.empty(fw * fh * 4, dtype=np.float32)
    r_img.pixels.foreach_get(r_px)
    r_px = r_px.reshape((fh, fw, 4))

    yy, xx = np.mgrid[0:fh, 0:fw]
    rad = np.hypot(xx - (fw - 1) * 0.5, yy - (fh - 1) * 0.5)
    blend = np.clip((374.0 - rad) / 16.0, 0.0, 1.0)
    blend = (blend * blend * (3.0 - 2.0 * blend))[:, :, None]

    # Subtle gold-violet inner frame trim tint
    rim_ring = np.exp(-((rad - 384.0) / 10.0) ** 2)[:, :, None]
    frame_tinted = frame_px.copy()
    frame_tinted[:, :, 0] = np.clip(frame_tinted[:, :, 0] + 0.12 * rim_ring[:, :, 0], 0.0, 1.0)
    frame_tinted[:, :, 1] = np.clip(frame_tinted[:, :, 1] + 0.06 * rim_ring[:, :, 0], 0.0, 1.0)
    frame_tinted[:, :, 2] = np.clip(frame_tinted[:, :, 2] + 0.18 * rim_ring[:, :, 0], 0.0, 1.0)

    comp = (frame_tinted * (1.0 - blend) + r_px * blend).astype(np.float32)
    comp[:, :, 3] = frame_px[:, :, 3]

    out_img = bpy.data.images.new(ICON_NAME, fw, fh, alpha=True, float_buffer=False)
    out_img.colorspace_settings.name = "sRGB"
    out_img.pixels.foreach_set(np.clip(comp, 0.0, 1.0).ravel())
    out_img.filepath_raw = str(out_png)
    out_img.file_format = "PNG"
    out_img.save()

    # Copy exact PNG to Content/ColdSteelData/AttachmentIcons20260913
    out_runtime = ICON_RUNTIME / ICON_NAME
    out_runtime.write_bytes(out_png.read_bytes())
    raw_tmp.unlink(missing_ok=True)
    print(f"ICON_SAVED {out_png} & {out_runtime}")


# ---------------------------------------------------------------------------
# 2. 6 Sculpted 3D VFX Static Meshes (cm scale -> scale_length=0.01)
# ---------------------------------------------------------------------------

def _add_crystal_prism(bm: bmesh.types.BMesh, uv_layer, base_pos: Vector, dir_vec: Vector, length_cm: float, radius_cm: float, sides: int = 6):
    """Build one clean faceted hexagonal/octagonal quartz crystal prism spire with UV0=(U_radial, V_height)."""
    d = dir_vec.normalized()
    up = Vector((0, 0, 1)) if abs(d.z) < 0.92 else Vector((1, 0, 0))
    t1 = d.cross(up).normalized()
    t2 = d.cross(t1).normalized()

    p0 = base_pos - d * (length_cm * 0.12)
    p1 = base_pos + d * (length_cm * 0.62)
    p2 = base_pos + d * length_cm

    r_base = []
    r_sh = []
    for k in range(sides):
        ang = (k / float(sides)) * 2.0 * math.pi
        rad_n = t1 * math.cos(ang) + t2 * math.sin(ang)
        asym = 1.0 + 0.16 * math.sin(ang * 2.0 + length_cm)
        r_base.append(bm.verts.new(p0 + rad_n * (radius_cm * asym)))
        r_sh.append(bm.verts.new(p1 + rad_n * (radius_cm * 0.78 * asym)))
    v_tip = bm.verts.new(p2)
    v_bot = bm.verts.new(p0 - d * (radius_cm * 0.25))

    for k in range(sides):
        k2 = (k + 1) % sides
        u0, u1 = k / float(sides), (k + 1) / float(sides)
        for verts, uvs in (
            ([r_base[k], r_base[k2], r_sh[k2], r_sh[k]], [(u0, 0.05), (u1, 0.05), (u1, 0.65), (u0, 0.65)]),
            ([r_sh[k], r_sh[k2], v_tip], [(u0, 0.65), (u1, 0.65), (0.5 * (u0 + u1), 1.0)]),
            ([r_base[k2], r_base[k], v_bot], [(u1, 0.05), (u0, 0.05), (0.5 * (u0 + u1), 0.0)]),
        ):
            f = bm.faces.new(verts)
            f.smooth = False
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv


def _export_bmesh_fbx(name: str, bm: bmesh.types.BMesh, fbx_path: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.01  # 1 Blender unit = 1 cm in UE5

    bm.normal_update()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()

    mat = bpy.data.materials.new(f"M_{name}")
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    sc.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_unit_scale=True,
        bake_space_transform=False,
        mesh_smooth_type="FACE",
        use_tspace=True,
        add_leaf_bones=False,
    )
    print(f"VFX_FBX_EXPORTED {name} tris={len(me.polygons)} -> {fbx_path}")


def build_all_vfx_meshes():
    # 1. ClusterS (Stage 1-2: 5 asymmetric crystal splinters, ~16 cm)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    specs_s = [
        (Vector((0, 0, 0)), Vector((0.15, 0.12, 1.0)), 14.5, 2.8),
        (Vector((2.2, 1.2, -1.0)), Vector((0.65, 0.35, 0.85)), 11.5, 2.2),
        (Vector((-2.0, -1.5, -0.5)), Vector((-0.60, -0.45, 0.80)), 10.5, 2.1),
        (Vector((1.0, -2.2, 0.5)), Vector((0.35, -0.75, 0.65)), 8.5, 1.7),
        (Vector((-1.4, 2.0, 0.2)), Vector((-0.45, 0.70, 0.72)), 9.0, 1.8),
    ]
    for bp, dv, ln, rd in specs_s:
        _add_crystal_prism(bm, uv, bp, dv, ln, rd, sides=6)
    _export_bmesh_fbx("SM_AstralCrystal_ClusterS", bm, VFX_DIR / "SM_AstralCrystal_ClusterS.fbx")

    # 2. ClusterM (Stage 3-5: 9-shard clustered burst, ~28 cm)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    _add_crystal_prism(bm, uv, Vector((0, 0, 0)), Vector((0.05, 0.05, 1.0)), 25.0, 4.2, sides=6)
    for i in range(8):
        ang = i * (2.0 * math.pi / 8.0) + (0.2 if i % 2 else -0.1)
        tilt = 0.52 + 0.22 * (i % 2)
        dir_v = Vector((math.cos(ang) * tilt, math.sin(ang) * tilt, 0.86 - 0.12 * (i % 2)))
        ln = 16.0 + 4.5 * ((i * 3) % 3)
        rd = 2.4 + 0.6 * (i % 2)
        _add_crystal_prism(bm, uv, Vector((math.cos(ang) * 2.5, math.sin(ang) * 2.5, -1.0)), dir_v, ln, rd, sides=6)
    _export_bmesh_fbx("SM_AstralCrystal_ClusterM", bm, VFX_DIR / "SM_AstralCrystal_ClusterM.fbx")

    # 3. CrownL (Stage 6 MAX: 15-shard jagged star-prism crystal crown, ~36 cm)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    _add_crystal_prism(bm, uv, Vector((0, 0, 0)), Vector((0.0, 0.0, 1.0)), 34.0, 5.2, sides=6)
    for i in range(14):
        ang = i * (2.0 * math.pi / 14.0)
        tier = i % 3
        tilt = 0.38 + 0.28 * tier
        dir_v = Vector((math.cos(ang) * tilt, math.sin(ang) * tilt, 0.92 - 0.16 * tier))
        ln = 24.0 - 3.0 * tier + 3.0 * math.sin(i * 1.7)
        rd = 3.2 - 0.45 * tier
        _add_crystal_prism(bm, uv, Vector((math.cos(ang) * (2.5 + 1.4 * tier), math.sin(ang) * (2.5 + 1.4 * tier), -1.5)), dir_v, ln, rd, sides=6)
    _export_bmesh_fbx("SM_AstralCrystal_CrownL", bm, VFX_DIR / "SM_AstralCrystal_CrownL.fbx")

    # 4. CrescentRing (Stage 3-6 orbiting tapered crescent arc in XY plane, radius ~48 cm)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    n_arc = 56
    r_ring = 48.0
    prof = [(-1.0, 0.0), (-0.4, 1.8), (0.4, 1.8), (1.0, 0.0), (0.4, -1.8), (-0.4, -1.8)]
    rings = []
    for k in range(n_arc):
        u = k / float(n_arc - 1)
        th = u * math.radians(260.0)
        taper = math.sin(u * math.pi) ** 0.72
        hw = 0.6 + 3.8 * taper
        c_th, s_th = math.cos(th), math.sin(th)
        row = []
        for pv, pz in prof:
            r_pt = r_ring + pv * hw
            row.append(bm.verts.new((c_th * r_pt, s_th * r_pt, pz * (0.35 + 0.65 * taper))))
        rings.append(row)
    for k in range(n_arc - 1):
        u0, u1 = k / float(n_arc - 1), (k + 1) / float(n_arc - 1)
        for j in range(len(prof)):
            j2 = (j + 1) % len(prof)
            v0, v1 = j / float(len(prof)), (j + 1) / float(len(prof))
            f = bm.faces.new((rings[k][j], rings[k][j2], rings[k + 1][j2], rings[k + 1][j]))
            f.smooth = True
            for loop, uvc in zip(f.loops, [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]):
                loop[uv].uv = uvc
    _export_bmesh_fbx("SM_AstralCrescentRing", bm, VFX_DIR / "SM_AstralCrescentRing.fbx")

    # 5. ShardNeedle (Razor-sharp 8-sided double-tapered needle along +X from 0 to 100 cm)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    sides = 8
    xs = [0.0, 18.0, 62.0, 100.0]
    rs = [0.0, 4.8, 3.6, 0.0]
    vs_rings = []
    for xi, r in zip(xs[1:-1], rs[1:-1]):
        ring = []
        for k in range(sides):
            ang = (k / float(sides)) * 2.0 * math.pi
            ring.append(bm.verts.new((xi, math.cos(ang) * r, math.sin(ang) * r)))
        vs_rings.append(ring)
    v_start = bm.verts.new((0.0, 0.0, 0.0))
    v_end = bm.verts.new((100.0, 0.0, 0.0))
    for k in range(sides):
        k2 = (k + 1) % sides
        u0, u1 = k / float(sides), (k + 1) / float(sides)
        for verts, uvs in (
            ([v_start, vs_rings[0][k], vs_rings[0][k2]], [(0.5 * (u0 + u1), 0.0), (u0, 0.25), (u1, 0.25)]),
            ([vs_rings[0][k], vs_rings[1][k], vs_rings[1][k2], vs_rings[0][k2]], [(u0, 0.25), (u0, 0.72), (u1, 0.72), (u1, 0.25)]),
            ([vs_rings[1][k], v_end, vs_rings[1][k2]], [(u0, 0.72), (0.5 * (u0 + u1), 1.0), (u1, 0.72)]),
        ):
            f = bm.faces.new(verts)
            f.smooth = False
            for loop, uvc in zip(f.loops, uvs):
                loop[uv].uv = uvc
    _export_bmesh_fbx("SM_AstralShardNeedle", bm, VFX_DIR / "SM_AstralShardNeedle.fbx")

    # 6. ShockRing (XY planar radial shockwave annulus inner=58 cm outer=100 cm, V=0..1 radial)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    segs = 64
    r_in, r_out = 58.0, 100.0
    in_v, out_v = [], []
    for k in range(segs):
        th = (k / float(segs)) * 2.0 * math.pi
        in_v.append(bm.verts.new((math.cos(th) * r_in, math.sin(th) * r_in, 0.0)))
        out_v.append(bm.verts.new((math.cos(th) * r_out, math.sin(th) * r_out, 0.0)))
    for k in range(segs):
        k2 = (k + 1) % segs
        u0, u1 = k / float(segs), (k + 1) / float(segs)
        f = bm.faces.new((in_v[k], out_v[k], out_v[k2], in_v[k2]))
        f.smooth = True
        for loop, uvc in zip(f.loops, [(u0, 0.0), (u0, 1.0), (u1, 1.0), (u1, 0.0)]):
            loop[uv].uv = uvc
    _export_bmesh_fbx("SM_AstralShockRing", bm, VFX_DIR / "SM_AstralShockRing.fbx")


# ---------------------------------------------------------------------------
# 3. Visual QA Render Board
# ---------------------------------------------------------------------------

def build_astral_qa_shader(base_png: Path, stem: str) -> bpy.types.Material:
    mat = bpy.data.materials.new(f"QA_Astral_{stem}")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    uv = nt.nodes.new("ShaderNodeTexCoord")

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    if base_png.exists():
        t_bc.image = bpy.data.images.load(str(base_png))
        t_bc.image.colorspace_settings.name = "sRGB"
    nt.links.new(uv.outputs["UV"], t_bc.inputs["Vector"])

    t_rc = nt.nodes.new("ShaderNodeTexImage")
    t_rc.image = bpy.data.images.load(str(BAKE_DIR / f"{stem}_Color.png"))
    t_rc.image.colorspace_settings.name = "sRGB"
    nt.links.new(uv.outputs["UV"], t_rc.inputs["Vector"])

    t_rn = nt.nodes.new("ShaderNodeTexImage")
    t_rn.image = bpy.data.images.load(str(BAKE_DIR / f"{stem}_Normal.png"))
    t_rn.image.colorspace_settings.name = "Non-Color"
    nt.links.new(uv.outputs["UV"], t_rn.inputs["Vector"])

    t_rm = nt.nodes.new("ShaderNodeTexImage")
    t_rm.image = bpy.data.images.load(str(BAKE_DIR / f"{stem}.png"))
    t_rm.image.colorspace_settings.name = "Non-Color"
    nt.links.new(uv.outputs["UV"], t_rm.inputs["Vector"])

    sep_m = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_rm.outputs["Color"], sep_m.inputs["Color"])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    nt.links.new(t_rc.outputs["Alpha"], mix_col.inputs["Factor"])
    nt.links.new(t_bc.outputs["Color"], mix_col.inputs["A"])
    nt.links.new(t_rc.outputs["Color"], mix_col.inputs["B"])

    mix_rgh = nt.nodes.new("ShaderNodeMix")
    mix_rgh.data_type = "FLOAT"
    mix_rgh.inputs["A"].default_value = 0.36
    nt.links.new(t_rc.outputs["Alpha"], mix_rgh.inputs["Factor"])
    nt.links.new(sep_m.outputs["Green"], mix_rgh.inputs["B"])

    mix_met = nt.nodes.new("ShaderNodeMix")
    mix_met.data_type = "FLOAT"
    mix_met.inputs["A"].default_value = 0.06
    nt.links.new(t_rc.outputs["Alpha"], mix_met.inputs["Factor"])
    nt.links.new(t_rm.outputs["Alpha"], mix_met.inputs["B"])

    # Iridescent Fresnel crystal emission preview matching astral_eclipse_pom.ush
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    mix_irid = nt.nodes.new("ShaderNodeMix")
    mix_irid.data_type = "RGBA"
    mix_irid.inputs["A"].default_value = (0.42, 0.24, 1.00, 1.0)
    mix_irid.inputs["B"].default_value = (0.42, 0.90, 1.00, 1.0)
    nt.links.new(lw.outputs["Facing"], mix_irid.inputs["Factor"])

    mul_cov = nt.nodes.new("ShaderNodeMath")
    mul_cov.operation = "MULTIPLY"
    nt.links.new(sep_m.outputs["Blue"], mul_cov.inputs[0])
    nt.links.new(t_rc.outputs["Alpha"], mul_cov.inputs[1])
    mul_str = nt.nodes.new("ShaderNodeMath")
    mul_str.operation = "MULTIPLY"
    nt.links.new(mul_cov.outputs["Value"], mul_str.inputs[0])
    mul_str.inputs[1].default_value = 2.6

    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.space = "TANGENT"
    nrm.inputs["Strength"].default_value = 1.0
    nt.links.new(t_rn.outputs["Color"], nrm.inputs["Color"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.40
    bump.inputs["Distance"].default_value = 0.0018
    nt.links.new(sep_m.outputs["Red"], bump.inputs["Height"])
    nt.links.new(nrm.outputs["Normal"], bump.inputs["Normal"])

    nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(mix_rgh.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(mix_met.outputs["Result"], bsdf.inputs["Metallic"])
    nt.links.new(mix_irid.outputs["Result"], bsdf.inputs["Emission Color"])
    nt.links.new(mul_str.outputs["Value"], bsdf.inputs["Emission Strength"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def render_blade_tile(variant: str, bdata: dict, stem: str, out_png: Path, ortho_scale: float | None = None, target: tuple[float, float, float] | None = None):
    v4_qa.setup_studio(640, 760, 44)
    sc = bpy.context.scene
    # Soft studio IBL for reflection/diffuse rays while preserving dark camera backdrop
    wnt = sc.world.node_tree
    wnt.nodes.clear()
    w_out = wnt.nodes.new("ShaderNodeOutputWorld")
    lp_ray = wnt.nodes.new("ShaderNodeLightPath")
    bg_cam = wnt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Color"].default_value = (0.05, 0.058, 0.070, 1.0)
    bg_cam.inputs["Strength"].default_value = 0.65
    bg_env = wnt.nodes.new("ShaderNodeBackground")
    bg_env.inputs["Color"].default_value = (0.76, 0.82, 0.92, 1.0)
    bg_env.inputs["Strength"].default_value = 0.95
    mix_sh = wnt.nodes.new("ShaderNodeMixShader")
    wnt.links.new(lp_ray.outputs["Is Camera Ray"], mix_sh.inputs["Fac"])
    wnt.links.new(bg_env.outputs["Background"], mix_sh.inputs[1])
    wnt.links.new(bg_cam.outputs["Background"], mix_sh.inputs[2])
    wnt.links.new(mix_sh.outputs["Shader"], w_out.inputs["Surface"])

    bpy.ops.import_scene.fbx(filepath=str(bdata["fbx"]))
    obj = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.polygons))

    # Load crystal dagger base diffuse (exact cached filename M_CrystalDagger.png)
    base_png = BC_DIR / "M_CrystalDagger.png"
    mat = build_astral_qa_shader(base_png, stem)
    slot = int(bdata.get("target_slot_index") or 0)
    if len(obj.data.materials) <= slot:
        obj.data.materials.append(mat)
    else:
        obj.data.materials[slot] = mat

    cam_d = bpy.data.cameras.new("QACam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = ortho_scale or 0.255
    cam_o = bpy.data.objects.new("QACam", cam_d)
    tgt = Vector(target or (0.0, 0.0, 0.174))
    cam_o.location = (tgt.x, 0.45, tgt.z)
    cam_o.rotation_euler = (tgt - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(cam_o)
    sc.camera = cam_o
    sc.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)


def render_vfx_preview_tile(out_png: Path):
    v4_qa.setup_studio(960, 480, 44)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.01  # match cm VFX FBX scale
    mat = bpy.data.materials.new("VFX_Preview_Mat")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (0.48, 0.94, 1.00, 1.0)
    mix.inputs["B"].default_value = (0.34, 0.16, 0.92, 1.0)
    nt.links.new(lw.outputs["Facing"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.15
    bsdf.inputs["Roughness"].default_value = 0.14
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Place 6 VFX meshes in cm space for clean side-by-side verification
    names = [
        ("SM_AstralCrystal_ClusterS.fbx", (-92.0, 0.0, -4.0), 1.35, (0.2, 0.0, 0.0)),
        ("SM_AstralCrystal_ClusterM.fbx", (-52.0, 0.0, -10.0), 1.05, (0.2, 0.0, 0.0)),
        ("SM_AstralCrystal_CrownL.fbx", (-6.0, 0.0, -14.0), 0.92, (0.2, 0.0, 0.0)),
        ("SM_AstralCrescentRing.fbx", (44.0, 0.0, 0.0), 0.36, (1.05, 0.0, 0.0)),
        ("SM_AstralShardNeedle.fbx", (64.0, 0.0, 12.0), 0.34, (0.0, -0.45, 0.0)),
        ("SM_AstralShockRing.fbx", (88.0, 0.0, -14.0), 0.19, (1.0, 0.0, 0.0)),
    ]
    for fn, loc, scl, rot in names:
        bpy.ops.import_scene.fbx(filepath=str(VFX_DIR / fn))
        o = max((x for x in bpy.context.selected_objects if x.type == "MESH"), key=lambda x: len(x.data.polygons))
        o.location = loc
        o.scale = (scl, scl, scl)
        o.rotation_euler = rot
        o.data.materials.clear()
        o.data.materials.append(mat)

    cam_d = bpy.data.cameras.new("VFXCam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 225.0
    cam_o = bpy.data.objects.new("VFXCam", cam_d)
    cam_o.location = (0.0, -250.0, 2.0)
    cam_o.rotation_euler = (Vector((0.0, 0.0, 2.0)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(cam_o)
    sc.camera = cam_o
    sc.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)


def compose_qa_board(blade_tiles: list[tuple[str, Path]], macro_tiles: list[Path], icon_png: Path, vfx_png: Path, out_board: Path):
    """Composite all 6 blade tiles, 2 macro closeups, 1024 icon, and 6 VFX meshes into 2560x1440 PNG using Blender images + NumPy."""
    W, H = 2560, 1440
    canvas = np.zeros((H, W, 4), dtype=np.float32)
    canvas[:, :, 0] = 0.086
    canvas[:, :, 1] = 0.098
    canvas[:, :, 2] = 0.118
    canvas[:, :, 3] = 1.0

    def paste_img(src_path: Path, x_px: int, top_y_px: int, tw: int, th: int):
        im = bpy.data.images.load(str(src_path))
        im.scale(tw, th)
        px = np.empty(tw * th * 4, dtype=np.float32)
        im.pixels.foreach_get(px)
        px = px.reshape((th, tw, 4))
        bpy.data.images.remove(im)
        # Blender image row 0 is bottom -> numpy top-down index maps y_bl = H - top_y_px - th
        y0 = H - top_y_px - th
        a = px[:, :, 3:4]
        canvas[y0 : y0 + th, x_px : x_px + tw, :3] = (
            canvas[y0 : y0 + th, x_px : x_px + tw, :3] * (1.0 - a) + px[:, :, :3] * a
        )

    for idx, (_label, tp) in enumerate(blade_tiles):
        paste_img(tp, 24 + idx * 422, 40, 405, 480)

    paste_img(macro_tiles[0], 24, 550, 560, 665)
    paste_img(macro_tiles[1], 608, 550, 560, 665)
    paste_img(icon_png, 1200, 620, 460, 460)
    paste_img(vfx_png, 1690, 640, 840, 420)

    out_im = bpy.data.images.new("QA_Astral", W, H, alpha=False, float_buffer=False)
    out_im.colorspace_settings.name = "sRGB"
    out_im.pixels.foreach_set(np.clip(canvas, 0.0, 1.0).ravel())
    out_im.filepath_raw = str(out_board)
    out_im.file_format = "PNG"
    out_im.save()
    bpy.data.images.remove(out_im)
    print(f"QA_BOARD_SAVED {out_board}")


def main():
    audit = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
    cd_blades = audit["weapons"]["crystal_dagger"]["blades"]

    icon_prod_path = ICON_PROD / ICON_NAME
    render_astral_eclipse_icon(icon_prod_path)
    build_all_vfx_meshes()

    blade_tiles = []
    for variant, stem in BLADE_TO_STEM.items():
        tp = TILES_DIR / f"tile_{variant}.png"
        render_blade_tile(variant, cd_blades[variant], stem, tp)
        blade_tiles.append((variant, tp))

    m_factory = TILES_DIR / "macro_factory.png"
    m_swift = TILES_DIR / "macro_swift.png"
    render_blade_tile("factory", cd_blades["factory"], BLADE_TO_STEM["factory"], m_factory, ortho_scale=0.088, target=(0.0, 0.0, 0.155))
    render_blade_tile("swift_blade", cd_blades["swift_blade"], BLADE_TO_STEM["swift_blade"], m_swift, ortho_scale=0.115, target=(0.0, 0.0, 0.165))

    vfx_tile = TILES_DIR / "vfx_meshes.png"
    render_vfx_preview_tile(vfx_tile)

    qa_board = REVIEW_DIR / "qa_astral_eclipse_6blades_and_icon.png"
    compose_qa_board(blade_tiles, [m_factory, m_swift], icon_prod_path, vfx_tile, qa_board)
    print("PHASE2_ART_AND_VFX_COMPLETE")


if __name__ == "__main__":
    main()
