"""Formal Production Authoring + 512x1024 Icon Script for 「定神熏香油 (calming_incense_oil)」.

Follows FPSGAME Potions V2 (PotionTiersV2_20261220) Dual-Drive Standard (WORKFLOW.md 4.1):
  - Script:           D:/FPS3D/FPSGAME/Tools/AlchemyWorkbench/author_calming_incense_v2.py
  - Formal Source:    F:/FPSGAMEData/ArtProduction/SourceAssets/Items/CalmingIncenseOil_20261221/
                      ├── Potion_CalmingIncense_V2_editable.blend
                      ├── Export/SM_Potion_CalmingIncense_{Shell,Liquid,Stopper,Closed}_LODs.fbx
                      ├── TexturesUE/T_PotionLabel_CalmingIncense_{BC,ORM,N}.png (1024x256)
                      ├── Textures2K/T_WaistV2_calming_incense_oil_{BC,M,R,B}.png (2048x512)
                      └── manifest_calming_incense.json
  - Formal 1x2 Icon:  D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/calming_incense_oil.png (512x1024 RGBA)
  - Review QA Sheet:  F:/FPSGAMEData/ArtReviews/Items/CalmingIncenseOil_20261221/CalmingIncenseOil_Icon_1x2_QA.png

Modes:
  python author_calming_incense_v2.py --mode textures
  blender --background --python author_calming_incense_v2.py -- --mode meshes
  blender --background --python author_calming_incense_v2.py -- --mode icon
  python author_calming_incense_v2.py --mode qa
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path
import numpy as np

CONCEPT_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/CalmingIncenseOil_Concept_20261221")
OUT_ROOT    = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/CalmingIncenseOil_20261221")
OUT_EXPORT  = OUT_ROOT / "Export"
OUT_TEX_UE  = OUT_ROOT / "TexturesUE"
OUT_TEX_2K  = OUT_ROOT / "Textures2K"
OUT_ICON    = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/calming_incense_oil.png")
QA_DIR      = Path(r"F:/FPSGAMEData/ArtReviews/Items/CalmingIncenseOil_20261221")
RAW_ICON    = OUT_ROOT / "calming_incense_oil_raw_1024x2048.png"
QA_SHEET    = QA_DIR / "CalmingIncenseOil_Icon_1x2_QA.png"

for d in (OUT_ROOT, OUT_EXPORT, OUT_TEX_UE, OUT_TEX_2K, OUT_ICON.parent, QA_DIR):
    d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Stage 1: Prepare 2048x512 Icon Masters + 1024x256 UE5 BC / ORM / DX Normal
# ---------------------------------------------------------------------------

def height_to_normal_dx(height_01: np.ndarray, strength: float = 2.4) -> np.ndarray:
    h = height_01.astype(np.float32)
    hx_r = np.roll(h, -1, axis=1)
    hx_l = np.roll(h,  1, axis=1)
    hy_d = np.pad(h[1:, :], ((0, 1), (0, 0)), mode="edge")
    hy_u = np.pad(h[:-1, :], ((1, 0), (0, 0)), mode="edge")
    dx = (hx_r - hx_l) * 0.5 * strength
    dy = (hy_d - hy_u) * 0.5 * strength
    nx, ny, nz = -dx, -dy, np.ones_like(h)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    out = np.stack([(nx * inv_len * 0.5 + 0.5), (ny * inv_len * 0.5 + 0.5), (nz * inv_len * 0.5 + 0.5)], axis=-1)
    return (np.clip(out, 0.0, 1.0) * 255.0).astype(np.uint8)


def build_textures():
    from PIL import Image

    # Ensure approved 2K waistband textures exist from concept generator
    src_bc = CONCEPT_DIR / "T_CalmingIncense_Waist_BC.png"
    src_m  = CONCEPT_DIR / "T_CalmingIncense_Waist_M.png"
    src_r  = CONCEPT_DIR / "T_CalmingIncense_Waist_R.png"
    src_b  = CONCEPT_DIR / "T_CalmingIncense_Waist_B.png"
    if not src_bc.exists():
        # Regenerate via concept script if missing
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import render_calming_incense_concept_sheet as cgen
        cgen.build_copperplate_waistband()

    # Copy 2K masters into formal SourceAssets/Textures2K/
    dst_bc_2k = OUT_TEX_2K / "T_WaistV2_calming_incense_oil_BC.png"
    dst_m_2k  = OUT_TEX_2K / "T_WaistV2_calming_incense_oil_M.png"
    dst_r_2k  = OUT_TEX_2K / "T_WaistV2_calming_incense_oil_R.png"
    dst_b_2k  = OUT_TEX_2K / "T_WaistV2_calming_incense_oil_B.png"
    shutil.copy2(src_bc, dst_bc_2k)
    shutil.copy2(src_m,  dst_m_2k)
    shutil.copy2(src_r,  dst_r_2k)
    shutil.copy2(src_b,  dst_b_2k)

    # Build VRAM-friendly 1024x256 UE5 textures (BC, packed ORM [R=AO, G=Roughness, B=Metallic], DX Normal)
    bc_2k = Image.open(dst_bc_2k).convert("RGB")
    m_2k  = Image.open(dst_m_2k).convert("L")
    r_2k  = Image.open(dst_r_2k).convert("L")
    b_2k  = Image.open(dst_b_2k).convert("L")

    H_ue, W_ue = 256, 1024
    vy = np.linspace(0.0, 1.0, H_ue, dtype=np.float32)[:, None]
    edge_mask = np.clip(np.minimum(vy, 1.0 - vy) / 0.06, 0.0, 1.0)
    ao_arr = np.broadcast_to(0.82 + 0.18 * edge_mask, (H_ue, W_ue))
    ao_ue = Image.fromarray((np.clip(ao_arr, 0.0, 1.0) * 255).astype(np.uint8), "L")

    bc_ue  = bc_2k.resize((W_ue, H_ue), Image.Resampling.LANCZOS)
    rgh_ue = r_2k.resize((W_ue, H_ue), Image.Resampling.LANCZOS)
    met_ue = m_2k.resize((W_ue, H_ue), Image.Resampling.LANCZOS)
    orm_ue = Image.merge("RGB", (ao_ue, rgh_ue, met_ue))

    bmp_ue = b_2k.resize((W_ue, H_ue), Image.Resampling.LANCZOS)
    nrm_ue = Image.fromarray(height_to_normal_dx(np.asarray(bmp_ue, dtype=np.float32) / 255.0, strength=2.4), "RGB")

    p_bc  = OUT_TEX_UE / "T_PotionLabel_CalmingIncense_BC.png"
    p_orm = OUT_TEX_UE / "T_PotionLabel_CalmingIncense_ORM.png"
    p_nrm = OUT_TEX_UE / "T_PotionLabel_CalmingIncense_N.png"
    bc_ue.save(p_bc)
    orm_ue.save(p_orm)
    nrm_ue.save(p_nrm)

    tex_manifest = {
        "CalmingIncense": {
            "item_id": "calming_incense_oil",
            "bc": str(p_bc),
            "orm": str(p_orm),
            "normal": str(p_nrm),
        }
    }
    (OUT_ROOT / "textures_manifest.json").write_text(json.dumps(tex_manifest, indent=2), encoding="utf-8")
    print("CALMING_INCENSE_TEXTURES_OK=1", flush=True)


# ---------------------------------------------------------------------------
# Stage 2: Author Formal Authoring_High + Game_LOD0/1/2 + Export 4 FBX LODGroups
# ---------------------------------------------------------------------------

PROFILE_GLASS = [
    (0.000, 0.0255), (0.004, 0.0295), (0.011, 0.0278), (0.020, 0.0265),
    (0.036, 0.0315), (0.056, 0.0348), (0.080, 0.0364), (0.100, 0.0358),
    (0.114, 0.0308), (0.128, 0.0228), (0.140, 0.0148), (0.152, 0.0132),
    (0.157, 0.0160), (0.161, 0.0156), (0.162, 0.0124),
]


def interp_r(z_val: float) -> float:
    for i in range(len(PROFILE_GLASS) - 1):
        z0, r0 = PROFILE_GLASS[i]
        z1, r1 = PROFILE_GLASS[i + 1]
        if z0 <= z_val <= z1:
            t = (z_val - z0) / max(1e-6, z1 - z0)
            return r0 + (r1 - r0) * t
    return PROFILE_GLASS[-1][1]


def build_meshes():
    import bpy
    import bmesh
    from mathutils import Matrix, Vector

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"

    def make_mat(name, rgb, rough, metallic=0.0, trans=0.0):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value = (*rgb, 1.0)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metallic
        if trans > 0.0:
            b.inputs["Transmission Weight"].default_value = trans
            b.inputs["IOR"].default_value = 1.50
        return m

    # Exact PotionTiersV1 material slot names!
    mats = {
        "Glass":  make_mat("Glass",  (0.94, 0.98, 0.97), 0.03, 0.0, 0.97),
        "Liquid": make_mat("Liquid", (0.045, 0.36, 0.22), 0.04, 0.0, 0.80),
        "Cork":   make_mat("Cork",   (0.24, 0.13, 0.055), 0.86, 0.0),
        "Trim":   make_mat("Trim",   (0.28, 0.19, 0.075), 0.25, 0.95),  # Antique Bronze
        "Brass":  make_mat("Brass",  (0.68, 0.50, 0.17),  0.20, 0.96),  # Burnished Gold
        "Wax":    make_mat("Wax",    (0.035, 0.26, 0.14), 0.22, 0.05),  # Sanctuary Jade Wax
        "Label":  make_mat("Label",  (0.10, 0.20, 0.15),  0.55, 0.0),
    }
    # Link 1K BC to Label for viewport preview
    bc_ue = OUT_TEX_UE / "T_PotionLabel_CalmingIncense_BC.png"
    if bc_ue.exists():
        nt = mats["Label"].node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        tex = nt.nodes.new("ShaderNodeTexImage")
        im = bpy.data.images.load(str(bc_ue), check_existing=True)
        im.colorspace_settings.name = "sRGB"
        tex.image = im
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    def assign_box_uvs(bm, scale=12.0):
        uv = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                co = lp.vert.co
                if az >= ax and az >= ay:
                    lp[uv].uv = (co.x * scale + 0.5, co.y * scale + 0.5)
                elif ax >= ay:
                    lp[uv].uv = (co.y * scale + 0.5, co.z * scale + 0.5)
                else:
                    lp[uv].uv = (co.x * scale + 0.5, co.z * scale + 0.5)

    def link_bm(col, name, bm, mat, part_tag):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        # Ensure zero >4-gon N-gons for clean MikkTSpace tangents
        ngons = [f for f in bm.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(bm, faces=ngons)
        if not bm.loops.layers.uv:
            assign_box_uvs(bm)
        me = bpy.data.meshes.new(name + "_Mesh")
        bm.to_mesh(me)
        bm.free()
        obj = bpy.data.objects.new(name, me)
        obj.data.materials.append(mat)
        obj["part"] = part_tag
        col.objects.link(obj)
        return obj

    def make_lathe(col, name, prof, mat, part_tag, n_seg=12, wall_t=0.0, smooth=False, cap_top=True, bevel_w=0.0, bevel_seg=0):
        bm = bmesh.new()
        rings = []
        for z, r in prof:
            ring = []
            for s in range(n_seg):
                th = 0.5 * math.pi + (s / n_seg) * 2.0 * math.pi
                ring.append(bm.verts.new((math.cos(th) * r, math.sin(th) * r, z)))
            rings.append(ring)
        for i in range(len(rings) - 1):
            for s in range(n_seg):
                sn = (s + 1) % n_seg
                f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
                f.smooth = smooth
        # Triangulate bottom (and optional top) pole cleanly
        c_bot = bm.verts.new((0.0, 0.0, prof[0][0]))
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            f = bm.faces.new((rings[0][sn], rings[0][s], c_bot))
            f.smooth = False
        if cap_top:
            c_top = bm.verts.new((0.0, 0.0, prof[-1][0]))
            for s in range(n_seg):
                sn = (s + 1) % n_seg
                f = bm.faces.new((rings[-1][s], rings[-1][sn], c_top))
                f.smooth = smooth
        assign_box_uvs(bm)
        obj = link_bm(col, name, bm, mat, part_tag)
        if wall_t > 0.0:
            mod = obj.modifiers.new("Solidify", "SOLIDIFY")
            mod.thickness = wall_t
            mod.offset = -1.0
        if bevel_w > 0.0 and bevel_seg > 0:
            bev = obj.modifiers.new("Bevel", "BEVEL")
            bev.width = bevel_w
            bev.segments = bevel_seg
        return obj

    def make_torus_obj(col, name, maj_r, min_r, maj_seg, min_seg, loc, rot, mat, part_tag):
        bm = bmesh.new()
        rings = []
        rot_m = Matrix.Translation(loc) @ Matrix.Rotation(rot[0], 4, "X") @ Matrix.Rotation(rot[1], 4, "Y") @ Matrix.Rotation(rot[2], 4, "Z")
        for i in range(maj_seg):
            a = (i / maj_seg) * math.tau
            ca, sa = math.cos(a), math.sin(a)
            ring = []
            for j in range(min_seg):
                b = (j / min_seg) * math.tau
                cb, sb = math.cos(b), math.sin(b)
                r = maj_r + min_r * cb
                p = rot_m @ Vector((r * ca, r * sa, min_r * sb))
                ring.append(bm.verts.new(p))
            rings.append(ring)
        for i in range(maj_seg):
            inxt = (i + 1) % maj_seg
            for j in range(min_seg):
                jnxt = (j + 1) % min_seg
                f = bm.faces.new((rings[i][j], rings[inxt][j], rings[inxt][jnxt], rings[i][jnxt]))
                f.smooth = True
        assign_box_uvs(bm)
        return link_bm(col, name, bm, mat, part_tag)

    def make_waistband(col, name, n_seg, n_rows, mat):
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.new("UVMap")
        z_min, z_max = 0.038, 0.098
        thickness = 0.0008
        out_r, in_r = [], []
        for ri in range(n_rows + 1):
            vf = ri / n_rows
            zv = z_min + (z_max - z_min) * vf
            rv = interp_r(zv) + 0.0012
            ro, ri_ = [], []
            for si in range(n_seg):
                uf = si / n_seg
                th = 0.5 * math.pi + uf * math.tau
                ca, sa = math.cos(th), math.sin(th)
                ri_.append(bm.verts.new((ca * rv, sa * rv, zv)))
                ro.append(bm.verts.new((ca * (rv + thickness), sa * (rv + thickness), zv)))
            out_r.append(ro)
            in_r.append(ri_)
        for ri in range(n_rows):
            v0, v1 = ri / n_rows, (ri + 1) / n_rows
            for si in range(n_seg):
                sn = (si + 1) % n_seg
                u0, u1 = si / n_seg, (si + 1) / n_seg
                f = bm.faces.new((out_r[ri][si], out_r[ri][sn], out_r[ri + 1][sn], out_r[ri + 1][si]))
                f.smooth = True
                for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                    lp[uv_layer].uv = uv
                # Back face visible through clear glass
                fi = bm.faces.new((in_r[ri][sn], in_r[ri][si], in_r[ri + 1][si], in_r[ri + 1][sn]))
                fi.smooth = True
                for lp in fi.loops:
                    lp[uv_layer].uv = (0.02, 0.50)
        for si in range(n_seg):
            sn = (si + 1) % n_seg
            ft = bm.faces.new((out_r[n_rows][si], out_r[n_rows][sn], in_r[n_rows][sn], in_r[n_rows][si]))
            fb = bm.faces.new((in_r[0][si], in_r[0][sn], out_r[0][sn], out_r[0][si]))
            for f in (ft, fb):
                f.smooth = False
                for lp in f.loops:
                    lp[uv_layer].uv = (0.02, 0.02)
        return link_bm(col, name, bm, mat, "Shell")

    def build_lod_collection(col_name: str, lod_lv: int):
        """lod_lv: -1=Authoring_High, 0=LOD0, 1=LOD1, 2=LOD2"""
        col = bpy.data.collections.new(col_name)
        scene.collection.children.link(col)
        sfx = {-1: "", 0: "_L0", 1: "_L1", 2: "_L2"}[lod_lv]

        # LOD resolution budgets aligned with PotionTiersV2 (~3k-5k LOD0, ~1.5k LOD1, ~650 LOD2)
        glass_bev_seg = {-1: 2, 0: 1, 1: 0, 2: 0}[lod_lv]
        oil_seg       = {-1: 24, 0: 18, 1: 12, 2: 10}[lod_lv]
        cork_seg      = {-1: 32, 0: 20, 1: 14, 2: 10}[lod_lv]
        wb_seg        = {-1: 48, 0: 36, 1: 24, 2: 16}[lod_lv]
        wb_rows       = {-1: 12, 0: 6,  1: 3,  2: 1}[lod_lv]
        ring_maj      = {-1: 48, 0: 32, 1: 20, 2: 12}[lod_lv]
        ring_min      = {-1: 14, 0: 10, 1: 7,  2: 5}[lod_lv]
        rib_steps     = {-1: 20, 0: 12, 1: 8,  2: 4}[lod_lv]
        chain_beads   = {-1: 18, 0: 14, 1: 10, 2: 0}[lod_lv]
        bead_u, bead_v = {-1: (10, 8), 0: (8, 6), 1: (6, 4), 2: (0, 0)}[lod_lv]
        seal_seg      = {-1: 28, 0: 20, 1: 14, 2: 10}[lod_lv]
        mote_count    = {-1: 38, 0: 16, 1: 0,  2: 0}[lod_lv]

        # 1) 12-Faceted Glass Decanter (Shell)
        make_lathe(
            col, f"Bottle_Glass{sfx}", PROFILE_GLASS, mats["Glass"], "Shell",
            n_seg=12, wall_t=0.0028 if lod_lv <= 0 else 0.0,
            smooth=False, cap_top=False,
            bevel_w=0.00085 if glass_bev_seg > 0 else 0.0, bevel_seg=glass_bev_seg,
        )

        # 2) Luminous Celadon-Jade Incense Oil (Liquid)
        oil_prof = [(z, max(0.002, r - 0.0034)) for z, r in PROFILE_GLASS if 0.006 <= z <= 0.116]
        oil_prof.insert(0, (0.006, 0.024))
        oil_prof.append((0.119, interp_r(0.119) - 0.0036))
        oil_prof.append((0.1175, (interp_r(0.119) - 0.0036) * 0.65))
        make_lathe(col, f"Liquid_Oil{sfx}", oil_prof, mats["Liquid"], "Liquid", n_seg=oil_seg, smooth=True, cap_top=True)

        # Suspended golden botanical motes inside oil (part of Liquid so they animate/pour with oil!)
        if mote_count > 0:
            bm_m = bmesh.new()
            rng_m = np.random.default_rng(77)
            for _ in range(mote_count):
                zm = float(rng_m.uniform(0.018, 0.110))
                rm = float(rng_m.uniform(0.002, max(0.005, interp_r(zm) - 0.007)))
                ang = float(rng_m.uniform(0, math.tau))
                res = bmesh.ops.create_icosphere(bm_m, subdivisions=1, radius=float(rng_m.uniform(0.0007, 0.0013)))
                bmesh.ops.transform(bm_m, matrix=Matrix.Translation((rm * math.cos(ang), rm * math.sin(ang), zm)), verts=res["verts"])
            assign_box_uvs(bm_m)
            link_bm(col, f"Liquid_Motes{sfx}", bm_m, mats["Brass"], "Liquid")

        # 3) Dark-Oak Cork Stopper + Antique-Bronze Cap + Censer-Ring Finial (Stopper)
        cork_prof = [(0.146, 0.0102), (0.161, 0.0114), (0.173, 0.0138), (0.175, 0.0124)]
        make_lathe(col, f"Stopper_Cork{sfx}", cork_prof, mats["Cork"], "Stopper", n_seg=cork_seg, smooth=True)
        cap_prof = [(0.172, 0.0136), (0.1755, 0.0144), (0.178, 0.0105), (0.180, 0.0042)]
        make_lathe(col, f"Stopper_Cap{sfx}", cap_prof, mats["Trim"], "Stopper", n_seg=cork_seg, smooth=True)
        make_torus_obj(
            col, f"Stopper_Finial{sfx}", 0.0068, 0.0016,
            max(12, ring_maj // 2), max(5, ring_min // 2 + 2),
            (0.0, 0.0, 0.1865), (math.pi * 0.5, 0.0, 0.0), mats["Brass"], "Stopper",
        )

        # 4) Copperplate Waistband (Shell)
        make_waistband(col, f"Waist_Label{sfx}", wb_seg, wb_rows, mats["Label"])

        # 5) 5 Hoops (Antique Bronze + Burnished Gold Waist Rims) (Shell)
        for idx_h, (hz, hr_add, h_rad, m_key) in enumerate([
            (0.004, 0.0012, 0.0020, "Trim"),
            (0.038, 0.0022, 0.0022, "Brass"),
            (0.098, 0.0022, 0.0022, "Brass"),
            (0.118, 0.0018, 0.0016, "Trim"),
            (0.148, 0.0020, 0.0024, "Trim"),
        ]):
            make_torus_obj(
                col, f"Hoop_{idx_h}{sfx}", interp_r(hz) + hr_add, h_rad,
                ring_maj, ring_min, (0.0, 0.0, hz), (0.0, 0.0, 0.0), mats[m_key], "Shell",
            )

        # 6) 4 Antique-Bronze Fluted Cage Ribs (Shell)
        bm_r = bmesh.new()
        for rib_deg in (45.0, 135.0, 225.0, 315.0):
            th = math.radians(rib_deg)
            prev = None
            for k in range(rib_steps + 1):
                t = k / rib_steps
                zv = 0.004 + (0.118 - 0.004) * t
                rv = interp_r(zv) + 0.0026
                c = Vector((math.cos(th) * rv, math.sin(th) * rv, zv))
                rad = Vector((math.cos(th), math.sin(th), 0.0))
                tan = Vector((-math.sin(th), math.cos(th), 0.0))
                ring = [bm_r.verts.new(c + tan * dx + rad * dy) for dx, dy in [(-0.0014, -0.0010), (0.0014, -0.0010), (0.0014, 0.0014), (-0.0014, 0.0014)]]
                if prev:
                    for q in range(4):
                        qn = (q + 1) % 4
                        f = bm_r.faces.new((prev[q], prev[qn], ring[qn], ring[q]))
                        f.smooth = True
                else:
                    bm_r.faces.new(ring[::-1])
                prev = ring
            bm_r.faces.new(prev)
        assign_box_uvs(bm_r)
        link_bm(col, f"Cage_Ribs{sfx}", bm_r, mats["Trim"], "Shell")

        # 7) Twin Burnished-Gold Beaded Shoulder Chains (Shell)
        if chain_beads > 0:
            bm_ch = bmesh.new()
            for ch_deg in (0.0, 180.0):
                th = math.radians(ch_deg)
                p0 = Vector((math.cos(th) * (interp_r(0.148) + 0.0032), math.sin(th) * (interp_r(0.148) + 0.0032), 0.148))
                p1 = Vector((math.cos(th) * (interp_r(0.098) + 0.0032), math.sin(th) * (interp_r(0.098) + 0.0032), 0.098))
                rad = Vector((math.cos(th), math.sin(th), 0.0))
                for bi in range(chain_beads):
                    t = bi / max(1, chain_beads - 1)
                    pos = p0.lerp(p1, t) + rad * (0.0045 * math.sin(t * math.pi))
                    res = bmesh.ops.create_uvsphere(bm_ch, u_segments=bead_u, v_segments=bead_v, radius=0.0017)
                    bmesh.ops.transform(bm_ch, matrix=Matrix.Translation(pos), verts=res["verts"])
            for f in bm_ch.faces:
                f.smooth = True
            assign_box_uvs(bm_ch)
            link_bm(col, f"Shoulder_Chains{sfx}", bm_ch, mats["Brass"], "Shell")
        else:
            # LOD2: sleek tapered shoulder strap silhouettes instead of tiny spheres
            bm_s = bmesh.new()
            for ch_deg in (0.0, 180.0):
                th = math.radians(ch_deg)
                rad = Vector((math.cos(th), math.sin(th), 0.0))
                tan = Vector((-math.sin(th), math.cos(th), 0.0))
                p0 = rad * (interp_r(0.148) + 0.0032) + Vector((0, 0, 0.148))
                p1 = rad * (interp_r(0.098) + 0.0032) + Vector((0, 0, 0.098))
                prev = None
                for k in range(5):
                    t = k / 4.0
                    c = p0.lerp(p1, t) + rad * (0.0045 * math.sin(t * math.pi))
                    ring = [bm_s.verts.new(c + tan * dx + rad * dy) for dx, dy in [(-0.0014, -0.0012), (0.0014, -0.0012), (0.0014, 0.0012), (-0.0014, 0.0012)]]
                    if prev:
                        for q in range(4):
                            qn = (q + 1) % 4
                            bm_s.faces.new((prev[q], prev[qn], ring[qn], ring[q])).smooth = True
                    prev = ring
            assign_box_uvs(bm_s)
            link_bm(col, f"Shoulder_Chains{sfx}", bm_s, mats["Brass"], "Shell")

        # 8) Sanctuary Jade Wax Seal + Embossed Gold Frame & Jewel Boss (Shell)
        sy = -(interp_r(0.036) + 0.0038)
        bm_wx = bmesh.new()
        bmesh.ops.create_cone(bm_wx, cap_ends=True, cap_tris=True, segments=seal_seg, radius1=0.0086, radius2=0.0084, depth=0.0032)
        bmesh.ops.transform(bm_wx, matrix=Matrix.Translation((0.0, sy, 0.036)) @ Matrix.Rotation(math.pi * 0.5, 4, "X"), verts=bm_wx.verts)
        for f in bm_wx.faces:
            f.smooth = True
        assign_box_uvs(bm_wx)
        link_bm(col, f"Wax_Seal{sfx}", bm_wx, mats["Wax"], "Shell")

        make_torus_obj(
            col, f"Wax_SealRim{sfx}", 0.0087, 0.0014, seal_seg, max(5, ring_min - 2),
            (0.0, sy - 0.0008, 0.036), (math.pi * 0.5, 0.0, 0.0), mats["Brass"], "Shell",
        )
        bm_bs = bmesh.new()
        bmesh.ops.create_uvsphere(bm_bs, u_segments=max(8, seal_seg // 2), v_segments=max(5, seal_seg // 3), radius=0.0036)
        bmesh.ops.transform(bm_bs, matrix=Matrix.Translation((0.0, sy - 0.0014, 0.036)) @ Matrix.Diagonal((1.0, 0.45, 1.0, 1.0)), verts=bm_bs.verts)
        for f in bm_bs.faces:
            f.smooth = True
        assign_box_uvs(bm_bs)
        link_bm(col, f"Wax_SealBoss{sfx}", bm_bs, mats["Brass"], "Shell")
        if lod_lv <= 0:
            make_torus_obj(
                col, f"Wax_SealInner{sfx}", 0.0054, 0.0007, max(16, seal_seg - 4), max(5, ring_min - 4),
                (0.0, sy - 0.0015, 0.036), (math.pi * 0.5, 0.0, 0.0), mats["Brass"], "Shell",
            )
        return col

    for cname, lv in (("Authoring_High", -1), ("Game_LOD0", 0), ("Game_LOD1", 1), ("Game_LOD2", 2)):
        build_lod_collection(cname, lv)

    # Save formal editable V2 .blend master on F:
    blend_out = OUT_ROOT / "Potion_CalmingIncense_V2_editable.blend"
    for col in bpy.data.collections:
        col.hide_viewport = col.name != "Authoring_High"
        col.hide_render = col.name != "Authoring_High"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))

    # Export 4 FBX LODGroups (Shell, Liquid, Stopper, Closed)
    def select_objs(objs):
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]

    def evaluated_copy_join(objs, name):
        copies = []
        deps = bpy.context.evaluated_depsgraph_get()
        for o in objs:
            me = bpy.data.meshes.new_from_object(o.evaluated_get(deps), depsgraph=deps)
            cp = bpy.data.objects.new(name, me)
            scene.collection.objects.link(cp)
            copies.append(cp)
        select_objs(copies)
        if len(copies) > 1:
            bpy.ops.object.join()
        res = bpy.context.object
        res.name = name
        bm_fix = bmesh.new()
        bm_fix.from_mesh(res.data)
        ngons = [f for f in bm_fix.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(bm_fix, faces=ngons)
            bm_fix.to_mesh(res.data)
            res.data.update()
        bm_fix.free()
        return res

    def collision_for(obj):
        me = bpy.data.meshes.new("CollisionHull")
        bm = bmesh.new()
        verts = [v.co.copy() for v in obj.data.vertices]
        zlo, zhi = min(v.z for v in verts), max(v.z for v in verts)
        for z in np.linspace(zlo, zhi, 8):
            nearby = [v for v in verts if abs(v.z - z) < max((zhi - zlo) / 12.0, 0.002)]
            if not nearby:
                continue
            rx = max(abs(v.x) for v in nearby)
            ry = max(abs(v.y) for v in nearby)
            for i in range(12):
                a = i * math.tau / 12.0
                bm.verts.new((rx * math.cos(a), ry * math.sin(a), z))
        res = bmesh.ops.convex_hull(bm, input=list(bm.verts), use_existing_faces=False)
        unused = [v for v in res.get("geom_interior", []) + res.get("geom_unused", []) if isinstance(v, bmesh.types.BMVert) and v.is_valid]
        if unused:
            bmesh.ops.delete(bm, geom=list(set(unused)), context="VERTS")
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(me); bm.free()
        hull = bpy.data.objects.new("UCX_" + obj.name + "_00", me)
        scene.collection.objects.link(hull)
        hull.hide_render = True
        return hull

    parts_to_export = ["Shell", "Liquid", "Stopper", "Closed"]
    lod_objs = {p: [] for p in parts_to_export}
    lod_tris = {p: [] for p in parts_to_export}
    lod_mats = {}

    for lod_i in (0, 1, 2):
        col = bpy.data.collections[f"Game_LOD{lod_i}"]
        col.hide_viewport = False
        bpy.context.view_layer.update()
        grouped = {"Shell": [], "Liquid": [], "Stopper": []}
        for o in col.objects:
            if o.type == "MESH":
                grouped[o.get("part", "Shell")].append(o)
        grouped["Closed"] = grouped["Shell"] + grouped["Liquid"] + grouped["Stopper"]
        for p in parts_to_export:
            base = f"SM_Potion_CalmingIncense_{p}"
            joined = evaluated_copy_join(grouped[p], f"{base}_LOD{lod_i}")
            joined.data.calc_loop_triangles()
            lod_objs[p].append(joined)
            lod_tris[p].append(len(joined.data.loop_triangles))
            if lod_i == 0:
                lod_mats[p] = [m.name for m in joined.data.materials]
        col.hide_viewport = True

    manifest = {
        "revision": "V2_CalmingIncense_20261221",
        "ue_folder": "/Game/Items/Consumables/PotionTiersV1",
        "blend": str(blend_out),
        "parts": {},
    }
    for p in parts_to_export:
        base = f"SM_Potion_CalmingIncense_{p}"
        grp = bpy.data.objects.new(base, None)
        scene.collection.objects.link(grp)
        grp["fbx_type"] = "LodGroup"
        for o in lod_objs[p]:
            o.parent = grp
        hull = collision_for(lod_objs[p][0]) if p != "Liquid" else None
        select_objs(lod_objs[p] + [grp] + ([hull] if hull else []))
        fbx_path = OUT_EXPORT / f"{base}_LODs.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_path),
            use_selection=True,
            object_types={"MESH", "EMPTY"},
            add_leaf_bones=False,
            bake_anim=False,
            mesh_smooth_type="FACE",
            axis_forward="-Y",
            axis_up="Z",
            use_tspace=True,
        )
        manifest["parts"][p] = {
            "name": base,
            "file": str(fbx_path),
            "lods_tris": lod_tris[p],
            "materials": lod_mats[p],
            "collision": bool(hull),
        }
        for o in lod_objs[p] + [grp] + ([hull] if hull else []):
            bpy.data.objects.remove(o, do_unlink=True)

    (OUT_ROOT / "manifest_calming_incense.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("CALMING_INCENSE_MESHES_OK=1 " + ", ".join(f"{p}={manifest['parts'][p]['lods_tris']}" for p in parts_to_export), flush=True)


# ---------------------------------------------------------------------------
# Stage 3: Render Official 1x2 Backpack Icon (1024x2048 Supersampled -> 512x1024)
# ---------------------------------------------------------------------------

def render_icon():
    import bpy
    from mathutils import Vector

    blend_in = OUT_ROOT / "Potion_CalmingIncense_V2_editable.blend"
    bpy.ops.wm.open_mainfile(filepath=str(blend_in))
    scene = bpy.context.scene

    for col in bpy.data.collections:
        col.hide_viewport = col.name != "Authoring_High"
        col.hide_render = col.name != "Authoring_High"

    # Exact PotionTiersV2 icon studio shaders (matching render_potion_icons_v2_20261220.py!)
    def ensure_p(mat):
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return nt, bsdf, out

    m_glass = bpy.data.materials.get("Glass")
    if m_glass:
        m_glass.use_nodes = True
        nt = m_glass.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        mix = nt.nodes.new("ShaderNodeMixShader")
        lp = nt.nodes.new("ShaderNodeLightPath")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        tr.inputs["Color"].default_value = (0.98, 0.99, 1.0, 1.0)
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (0.95, 0.99, 0.98, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.025
        bsdf.inputs["IOR"].default_value = 1.50
        bsdf.inputs["Transmission Weight"].default_value = 1.0
        bsdf.inputs["Coat Weight"].default_value = 0.85
        bsdf.inputs["Coat Roughness"].default_value = 0.015
        nt.links.new(lp.outputs["Is Shadow Ray"], mix.inputs["Fac"])
        nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    m_liq = bpy.data.materials.get("Liquid")
    if m_liq:
        m_liq.use_nodes = True
        nt = m_liq.node_tree; nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        mix = nt.nodes.new("ShaderNodeMixShader")
        lp = nt.nodes.new("ShaderNodeLightPath")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        tr.inputs["Color"].default_value = (0.14, 0.72, 0.44, 1.0)
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (0.09, 0.62, 0.36, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.03
        bsdf.inputs["IOR"].default_value = 1.44
        bsdf.inputs["Transmission Weight"].default_value = 0.92
        bsdf.inputs["Emission Color"].default_value = (0.08, 0.48, 0.28, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 0.14
        vol = nt.nodes.new("ShaderNodeVolumeAbsorption")
        vol.inputs["Color"].default_value = (0.03, 0.46, 0.24, 1.0)
        vol.inputs["Density"].default_value = 7.8
        nt.links.new(lp.outputs["Is Shadow Ray"], mix.inputs["Fac"])
        nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    m_lbl = bpy.data.materials.get("Label")
    if m_lbl:
        nt, bsdf, _ = ensure_p(m_lbl)
        for sfx, slot, cs in [("BC", "Base Color", "sRGB"), ("M", "Metallic", "Non-Color"), ("R", "Roughness", "Non-Color")]:
            n = nt.nodes.new("ShaderNodeTexImage")
            im = bpy.data.images.load(str(OUT_TEX_2K / f"T_WaistV2_calming_incense_oil_{sfx}.png"), check_existing=True)
            im.colorspace_settings.name = cs
            n.image = im
            nt.links.new(n.outputs["Color"], bsdf.inputs[slot])
        nb = nt.nodes.new("ShaderNodeTexImage")
        imb = bpy.data.images.load(str(OUT_TEX_2K / "T_WaistV2_calming_incense_oil_B.png"), check_existing=True)
        imb.colorspace_settings.name = "Non-Color"
        nb.image = imb
        bmp = nt.nodes.new("ShaderNodeBump")
        bmp.inputs["Strength"].default_value = 0.26
        bmp.inputs["Distance"].default_value = 0.0008
        nt.links.new(nb.outputs["Color"], bmp.inputs["Height"])
        nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])

    m_cork = bpy.data.materials.get("Cork")
    if m_cork:
        nt, bsdf, _ = ensure_p(m_cork)
        ns = nt.nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 140.0; ns.inputs["Detail"].default_value = 8.0
        rmp = nt.nodes.new("ShaderNodeValToRGB")
        rmp.color_ramp.elements[0].color = (0.14, 0.075, 0.032, 1.0)
        rmp.color_ramp.elements[1].color = (0.34, 0.185, 0.078, 1.0)
        nt.links.new(ns.outputs["Fac"], rmp.inputs["Fac"])
        nt.links.new(rmp.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.86

    # Match V2 Cycles studio config (transparent RGBA, AgX High Contrast, GPU)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 160
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 14
    scene.cycles.transmission_bounces = 10
    scene.cycles.glossy_bounces = 8
    scene.cycles.transparent_max_bounces = 14
    scene.cycles.volume_bounces = 2
    scene.cycles.device = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "CUDA"
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = True
        scene.cycles.device = "GPU"
    except Exception:
        pass
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 2048
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - High Contrast"
    scene.view_settings.exposure = 0.04

    world = bpy.data.worlds.new("CalmingIconWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.18, 0.21, 0.26, 1.0)
        bg.inputs["Strength"].default_value = 0.30
    scene.world = world

    def add_light(name, pos, energy, shape, size, size_y, rgb, target):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy; ld.color = rgb; ld.shape = shape; ld.size = size
        if shape == "RECTANGLE" and size_y is not None:
            ld.size_y = size_y
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(pos)
        lo.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()

    # Exact scaled V2 5-light studio rig (bottle center at Z=0.095m)
    tgt = (0.0, 0.0, 0.094)
    add_light("KeyTopFront",   (-0.72, -0.92, 1.05), 14.0, "DISK",      0.32, None, (1.00, 0.97, 0.92), tgt)
    add_light("LabelSoftFill", ( 0.28, -1.24, 0.06),  7.2, "RECTANGLE", 0.42, 0.26, (0.99, 0.98, 1.00), tgt)
    add_light("RimStripLeft",  (-0.84,  0.08, 0.16), 14.5, "RECTANGLE", 0.12, 0.96, (0.94, 0.99, 1.00), tgt)
    add_light("RimStripRight", ( 0.88, -0.08, 0.14), 11.5, "RECTANGLE", 0.12, 0.96, (1.00, 0.94, 0.85), tgt)
    add_light("CoreBacklight", ( 0.00,  0.72, 0.09),  7.0, "RECTANGLE", 0.16, 0.42, (0.88, 1.00, 0.94), tgt)

    # Orthographic slight-elevated front-3/4 camera matching all 11 V2 potion icons!
    cam_d = bpy.data.cameras.new("IconCam")
    cam_d.type = "ORTHO"
    cam_o = bpy.data.objects.new("IconCam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    # Slight 11 deg yaw + 10 deg elevation so front crest is dead-center & crisp while revealing 3D shoulders & chains
    dist = 1.0
    yaw = math.radians(-10.0)
    elev = math.radians(10.0)
    cam_o.location = Vector((math.sin(yaw) * math.cos(elev) * dist, -math.cos(yaw) * math.cos(elev) * dist, 0.094 + math.sin(elev) * dist))
    cam_o.rotation_euler = (Vector(tgt) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()

    # Exact tight ortho fit over Authoring_High vertices
    col_hi = bpy.data.collections["Authoring_High"]
    pts = [o.matrix_world @ Vector(v) for o in col_hi.objects if o.type == "MESH" for v in o.bound_box]
    inv = cam_o.matrix_world.inverted()
    lpts = [inv @ v for v in pts]
    lo = Vector((min(v.x for v in lpts), min(v.y for v in lpts), 0.0))
    hi = Vector((max(v.x for v in lpts), max(v.y for v in lpts), 0.0))
    cam_o.location += cam_o.matrix_world.to_3x3() @ ((lo + hi) * 0.5)
    cam_d.sensor_fit = "VERTICAL"
    cam_d.ortho_scale = max(hi.y - lo.y, (hi.x - lo.x) / 0.5) * 1.11
    bpy.context.view_layer.update()

    scene.render.filepath = str(RAW_ICON)
    bpy.ops.render.render(write_still=True)
    print(f"CALMING_INCENSE_RAW_ICON_OK={RAW_ICON}", flush=True)


# ---------------------------------------------------------------------------
# Stage 4: Downsample to 512x1024 RGBA Game Icon + Generate QA Review Sheet
# ---------------------------------------------------------------------------

def postprocess_icon_and_qa():
    from PIL import Image, ImageDraw, ImageEnhance

    raw = Image.open(RAW_ICON).convert("RGBA")
    bbox = raw.getchannel("A").getbbox()
    if bbox is None:
        raise RuntimeError("Empty alpha on CalmingIncenseOil icon!")
    cropped = raw.crop(bbox)
    cw, ch = cropped.size
    tw, th = 512, 1024
    scale = min((tw * 0.86) / cw, (th * 0.90) / ch)
    nw, nh = max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))
    resized = cropped.resize((nw, nh), Image.Resampling.LANCZOS)

    rgb = resized.convert("RGB")
    rgb = ImageEnhance.Contrast(rgb).enhance(1.05)
    rgb = ImageEnhance.Color(rgb).enhance(1.06)
    r, g, b = rgb.split()
    polished = Image.merge("RGBA", (r, g, b, resized.getchannel("A")))

    canvas = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    px = (tw - nw) // 2
    py = (th - nh) // 2 + 4
    py = min(max(py, 10), th - nh - 10)
    canvas.paste(polished, (px, py), polished)
    canvas.save(OUT_ICON, "PNG", optimize=True)
    print(f"SAVED_GAME_ICON={OUT_ICON} fill={nw/tw:.2f}x{nh/th:.2f}", flush=True)

    # Compare directly against Purify & HP Special icons on ColdSteel 1x2 slot sheet!
    sheet = Image.new("RGB", (1480, 1080), (18, 21, 26))
    draw = ImageDraw.Draw(sheet)

    def draw_slot(icon_img, x, y, w, h, border_col, label):
        draw.rectangle([x - 3, y - 3, x + w + 3, y + h + 3], fill=(32, 35, 42), outline=border_col, width=3)
        if h == w * 2:
            draw.line([(x + 4, y + h // 2), (x + w - 4, y + h // 2)], fill=(48, 52, 62), width=2)
        bg = Image.new("RGBA", (w, h), (32, 35, 42, 255))
        im_r = icon_img.resize((w, h), Image.Resampling.LANCZOS)
        sheet.paste(Image.alpha_composite(bg, im_r).convert("RGB"), (x, y))
        draw.text((x, y + h + 10), label, fill=(220, 226, 232))

    # Hero 512x1024 ColdSteel epic purple-gold border slot
    draw_slot(canvas, 40, 22, 512, 1024, (176, 118, 228), "calming_incense_oil (512x1024)")

    # Alpha checker 256x512
    ck = Image.new("RGBA", (256, 512), (205, 205, 205, 255))
    cd = ImageDraw.Draw(ck)
    for yy in range(0, 512, 16):
        for xx in range(0, 256, 16):
            if ((xx // 16) + (yy // 16)) % 2 == 1:
                cd.rectangle([xx, yy, xx + 15, yy + 15], fill=(160, 160, 160, 255))
    sheet.paste(Image.alpha_composite(ck, canvas.resize((256, 512), Image.Resampling.LANCZOS)).convert("RGB"), (600, 22))
    draw.text((600, 544), "Alpha Check (256x512)", fill=(200, 210, 220))

    # Side-by-side comparison with existing V2 potions at game grid size (180x360)
    ref_icons = [
        ("purify_elixir", Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/purify_elixir.png")),
        ("hp_potion_special", Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/hp_potion_special.png")),
        ("calming_incense_oil", OUT_ICON),
    ]
    for idx, (lbl, p) in enumerate(ref_icons):
        if p.exists():
            im_ref = Image.open(p).convert("RGBA")
            draw_slot(im_ref, 900 + idx * 185, 22, 165, 330, (176, 118, 228) if idx == 2 else (130, 138, 148), lbl)

    # Small HUD sizes
    for tw_s, th_s, ox in [(128, 256, 900), (64, 128, 1060)]:
        draw_slot(canvas, ox, 420, tw_s, th_s, (176, 118, 228), f"{tw_s}x{th_s}")

    draw.text((600, 620), f"Fill Ratio: W={nw/tw*100:.1f}% H={nh/th*100:.1f}%", fill=(160, 224, 175))
    draw.text((600, 650), "Grid: 1x2 | MaxStack: 3 | Model: SM_Potion_CalmingIncense_* (3 LODs + UCX)", fill=(195, 205, 215))
    sheet.save(QA_SHEET, "PNG")
    print(f"SAVED_QA_SHEET={QA_SHEET}", flush=True)


def main():
    mode = "all"
    if "--mode" in sys.argv:
        i = sys.argv.index("--mode")
        if i + 1 < len(sys.argv):
            mode = sys.argv[i + 1]
    if mode in ("all", "textures"):
        build_textures()
    if mode in ("all", "meshes"):
        build_meshes()
    if mode in ("all", "icon"):
        render_icon()
    if mode in ("all", "qa"):
        postprocess_icon_and_qa()


if __name__ == "__main__":
    main()
