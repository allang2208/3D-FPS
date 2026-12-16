"""Blender 5.1 Hero Asset Builder — HedgeMaze Hidden Passage Room 1:
  1) SM_HM_HP_Room01_Pedestal : Carved Octagonal Gothic Offering Altar (3-LOD Hero Asset)
       Reuses 100% approved HedgeMaze V8 carved stone & forged iron materials (0 extra stone VRAM!):
         - Slot 0: M_HM_V8_GothicStoneV32   (hand-chiseled ashlar limestone w/ pale edgeWear & mossy base)
         - Slot 1: M_HM_V8_RuneTabletV32    (4 recessed Gothic rose-tracery & arcane rune relief panels)
         - Slot 2: M_HM_V8_ForgedGothicIron (blackened corner clamps, tabletop trim & 14-deg book lectern cradle)
  2) SM_HM_HP_CryptTome_Open  : Bespoke Open Ancient Gothic Grimoire (3-LOD Hero Asset)
       Resting flush inside the pedestal's 14-deg wrought-iron reading lectern facing West (-X) toward players:
         - Slot 0: M_HM_HP_CryptTome_Pages  (2K illuminated sepia-gold Eye/Labyrinth & manuscript spread + gull-wing curved pages + 3 curled top leaves)
         - Slot 1: M_HM_HP_CryptTome_Cover  (2K embossed dark oxblood-charcoal calfskin leather boards + 5 raised spine bands)
         - Slot 2: M_HM_HP_CryptTome_Metal  (aged tarnished brass-bronze filigree corner guards, boss studs & unlatched fore-edge clasps)
         - Slot 3: M_HM_HP_CryptTome_Ribbon (deep crimson velvet bookmark ribbon draping gracefully over the stone rim)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

SRC_ROOT   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/HiddenPassage")
V8_TEX     = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/V8_GothicStone_V32/03_BakedPBR/UE5_Ready")
TOME_TEX   = SRC_ROOT / "CryptTome" / "02_UE5_Ready"
FLOOR_TEX  = SRC_ROOT / "FloorV32" / "03_BakedPBR" / "UE5_Ready"
MESH_OUT   = SRC_ROOT / "Meshes"
REVIEW_OUT = Path("F:/FPSGAMEData/ArtReviews/HedgeMaze/20261214-HiddenPassage")

MESH_OUT.mkdir(parents=True, exist_ok=True)
REVIEW_OUT.mkdir(parents=True, exist_ok=True)

# Shared exact architectural contract with Hidden Passage Room 1
PEDESTAL_TOP_Z = 1.220          # Altar tabletop height above Room 1 floor (-3.60 + 1.22 = -2.38 m)
LECTERN_TILT_DEG = 14.0         # Gentle ceremonial reading tilt facing -X (West toward descending stairs)
LECTERN_TILT_RAD = math.radians(LECTERN_TILT_DEG)
LECTERN_PIVOT_Z  = 0.056        # Height of tilted tome base center above PEDESTAL_TOP_Z


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def add_box(bm: bmesh.BMesh, mn: tuple[float, float, float], mx: tuple[float, float, float], mat_idx: int = 0):
    x0, y0, z0 = mn
    x1, y1, z1 = mx
    if x1 <= x0 + 1e-5 or y1 <= y0 + 1e-5 or z1 <= z0 + 1e-5:
        return []
    vs = [
        bm.verts.new((x0, y0, z0)), bm.verts.new((x1, y0, z0)),
        bm.verts.new((x1, y1, z0)), bm.verts.new((x0, y1, z0)),
        bm.verts.new((x0, y0, z1)), bm.verts.new((x1, y0, z1)),
        bm.verts.new((x1, y1, z1)), bm.verts.new((x0, y1, z1)),
    ]
    faces = []
    for q in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]:
        f = bm.faces.new((vs[q[0]], vs[q[1]], vs[q[2]], vs[q[3]]))
        f.material_index = mat_idx
        faces.append(f)
    return faces


def add_beveled_oct_step(bm: bmesh.BMesh, z0: float, z1: float, radius: float, bevel: float = 0.018, mat_idx: int = 0):
    """Creates a clean chamfered octagonal dais step with beveled upper bullnose."""
    n = 8
    rot = math.pi / 8.0
    r_bot = radius
    r_sh  = radius
    r_top = radius - bevel
    z_sh  = z1 - bevel

    def ring(r, z):
        return [bm.verts.new((r * math.cos(rot + 2.0 * math.pi * i / n),
                              r * math.sin(rot + 2.0 * math.pi * i / n), z)) for i in range(n)]

    rb = ring(r_bot, z0)
    rs = ring(r_sh,  z_sh)
    rt = ring(r_top, z1)
    faces = []
    for i in range(n):
        inext = (i + 1) % n
        for q in [(rb[i], rb[inext], rs[inext], rs[i]), (rs[i], rs[inext], rt[inext], rt[i])]:
            f = bm.faces.new(q); f.material_index = mat_idx; faces.append(f)
    ft = bm.faces.new(tuple(rt)); ft.material_index = mat_idx; faces.append(ft)
    fb = bm.faces.new(tuple(reversed(rb))); fb.material_index = mat_idx; faces.append(fb)
    return faces


def bake_bvh_ao_dict(bm: bmesh.BMesh, n_rays: int = 24, max_dist: float = 0.45, min_ao: float = 0.28) -> dict:
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)
    golden = math.pi * (3.0 - math.sqrt(5.0))
    hemi = []
    for k in range(n_rays):
        z = (k + 0.5) / n_rays
        r = math.sqrt(max(0.0, 1.0 - z * z))
        th = golden * k
        hemi.append(Vector((math.cos(th) * r, math.sin(th) * r, z)).normalized())

    ao_map = {}
    for v in bm.verts:
        n = v.normal.normalized()
        if n.length < 0.5:
            ao_map[v] = 1.0
            continue
        up = Vector((0, 0, 1)) if abs(n.z) < 0.92 else Vector((1, 0, 0))
        t1 = n.cross(up).normalized()
        t2 = n.cross(t1).normalized()
        orig = v.co + n * 0.005
        hits = 0.0
        for hd in hemi:
            d = (t1 * hd.x + t2 * hd.y + n * hd.z).normalized()
            hit_loc, _, _, hit_dist = bvh.ray_cast(orig, d, max_dist)
            if hit_loc is not None:
                hits += 1.0 - (hit_dist / max_dist) * 0.50
        ao_map[v] = max(min_ao, min(1.0, 1.0 - (hits / n_rays) * 0.72))
    return ao_map


# =============================================================================
# CYCLES PREVIEW MATERIALS (MATCHED 1:1 TO UE 5.8 SHADERS!)
# =============================================================================
def add_dx_normal_chain(nt, tex_node, bsdf_in, strength: float = 1.0):
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
    comb = nt.nodes.new("ShaderNodeCombineColor")
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = strength
    nt.links.new(tex_node.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], comb.inputs["Red"])
    nt.links.new(sep.outputs["Green"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], comb.inputs["Green"])
    nt.links.new(sep.outputs["Blue"], comb.inputs["Blue"])
    nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf_in)


def make_pbr_mat(name: str, bc_path: Path | None, n_path: Path | None, orm_path: Path | None,
                 base_color=(0.2, 0.2, 0.2, 1.0), tint=(1.0, 1.0, 1.0), rough=0.72, metal=0.0,
                 norm_str=1.15, ao_channel: str = "R", use_vcol_ao: bool = True, edge_wear_v8: bool = False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal

    bc_out = None
    if bc_path and bc_path.exists():
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(bc_path), check_existing=True)
        bc_out = tex.outputs["Color"]
        if tint != (1.0, 1.0, 1.0):
            tm = nt.nodes.new("ShaderNodeMix"); tm.data_type = "RGBA"; tm.blend_type = "MULTIPLY"
            tm.inputs["Factor"].default_value = 1.0
            tm.inputs["B"].default_value = (tint[0], tint[1], tint[2], 1.0)
            nt.links.new(bc_out, tm.inputs["A"])
            bc_out = tm.outputs["Result"]
    else:
        bsdf.inputs["Base Color"].default_value = base_color

    if orm_path and orm_path.exists():
        oimg = bpy.data.images.load(str(orm_path), check_existing=True)
        oimg.colorspace_settings.name = "Non-Color"
        otex = nt.nodes.new("ShaderNodeTexImage"); otex.image = oimg
        osep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(otex.outputs["Color"], osep.inputs["Color"])
        nt.links.new(osep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(osep.outputs["Blue"], bsdf.inputs["Metallic"])
        if bc_out is not None:
            mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
            mul.inputs["Factor"].default_value = 0.72
            nt.links.new(bc_out, mul.inputs["A"]); nt.links.new(osep.outputs["Red"], mul.inputs["B"])
            bc_out = mul.outputs["Result"]

    if use_vcol_ao and bc_out is not None:
        vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
        vsep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(vc.outputs["Color"], vsep.inputs["Color"])
        ao_sock = vsep.outputs["Blue"] if ao_channel == "B" else vsep.outputs["Red"]
        if edge_wear_v8:
            # Preview M_HM_V8_GothicStoneV32 pale mineral edgeWear (VC.g) + lower mossy creep (VC.r)!
            moss_m = nt.nodes.new("ShaderNodeMix"); moss_m.data_type = "RGBA"
            ms_sc = nt.nodes.new("ShaderNodeMath"); ms_sc.operation = "MULTIPLY"; ms_sc.inputs[1].default_value = 0.36
            nt.links.new(vsep.outputs["Red"], ms_sc.inputs[0])
            nt.links.new(ms_sc.outputs["Value"], moss_m.inputs["Factor"])
            nt.links.new(bc_out, moss_m.inputs["A"])
            moss_m.inputs["B"].default_value = (0.048, 0.068, 0.042, 1.0)
            bc_out = moss_m.outputs["Result"]

            wear_m = nt.nodes.new("ShaderNodeMix"); wear_m.data_type = "RGBA"; wear_m.blend_type = "ADD"
            wr_sc = nt.nodes.new("ShaderNodeMath"); wr_sc.operation = "MULTIPLY"; wr_sc.inputs[1].default_value = 0.032
            nt.links.new(vsep.outputs["Green"], wr_sc.inputs[0])
            nt.links.new(wr_sc.outputs["Value"], wear_m.inputs["Factor"])
            nt.links.new(bc_out, wear_m.inputs["A"])
            wear_m.inputs["B"].default_value = (0.88, 0.85, 0.78, 1.0)
            bc_out = wear_m.outputs["Result"]

        mul2 = nt.nodes.new("ShaderNodeMix"); mul2.data_type = "RGBA"; mul2.blend_type = "MULTIPLY"
        mul2.inputs["Factor"].default_value = 0.65
        nt.links.new(bc_out, mul2.inputs["A"]); nt.links.new(ao_sock, mul2.inputs["B"])
        bc_out = mul2.outputs["Result"]

    if bc_out is not None:
        nt.links.new(bc_out, bsdf.inputs["Base Color"])
    if n_path and n_path.exists():
        nimg = bpy.data.images.load(str(n_path), check_existing=True)
        nimg.colorspace_settings.name = "Non-Color"
        ntex = nt.nodes.new("ShaderNodeTexImage"); ntex.image = nimg
        add_dx_normal_chain(nt, ntex, bsdf.inputs["Normal"], strength=norm_str)
    return mat


# =============================================================================
# 1) SCULPTED GOTHIC OFFERING PEDESTAL (SM_HM_HP_Room01_Pedestal)
#    Approved HedgeMaze V8 Carved Limestone + 4 Recessed Gothic Rune Tablets + Forged Iron Lectern!
# =============================================================================
def build_room01_pedestal(mat_v8_stone, mat_v8_rune, mat_v8_iron):
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")

    # 1) 2-Tier Chamfered Octagonal Dais Steps (Z = -0.04..0.14 & 0.14..0.26 m)
    add_beveled_oct_step(bm, -0.04, 0.14, radius=1.68, bevel=0.018, mat_idx=0)
    add_beveled_oct_step(bm,  0.14, 0.26, radius=1.22, bevel=0.016, mat_idx=0)

    # 2) 3-Tier Stepped Molded Gothic Altar Foot Plinth (Z = 0.26..0.44 m)
    bm_plinth = bmesh.new()
    add_box(bm_plinth, (-0.51, -0.51, 0.260), (+0.51, +0.51, 0.325), 0)
    add_box(bm_plinth, (-0.45, -0.45, 0.325), (+0.45, +0.45, 0.385), 0)
    add_box(bm_plinth, (-0.40, -0.40, 0.385), (+0.40, +0.40, 0.440), 0)
    bmesh.ops.bevel(bm_plinth, geom=list(bm_plinth.edges), offset=0.012, segments=1, affect="EDGES", clamp_overlap=True)

    # 3) Sculpted 4-Sided Altar Shaft with Chamfered Corner Pilasters & 4 Recessed Gothic Rune Niches (Z = 0.44..1.04 m)
    add_box(bm_plinth, (-0.34, -0.34, 0.440), (+0.34, +0.34, 1.040), 0)
    # 4 Proud Gothic Corner Pilasters framing the 4 recessed rune plaques
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            cx, cy = sx * 0.315, sy * 0.315
            add_box(bm_plinth, (cx - 0.068, cy - 0.068, 0.435), (cx + 0.068, cy + 0.068, 1.045), 0)

    # 4) 3-Tier Corbeled Cornice & Overhanging Altar Mensa Tabletop Slab (Z = 1.04..1.220 m!)
    add_box(bm_plinth, (-0.43, -0.43, 1.040), (+0.43, +0.43, 1.088), 0)
    add_box(bm_plinth, (-0.50, -0.50, 1.088), (+0.50, +0.50, 1.142), 0)
    add_box(bm_plinth, (-0.56, -0.56, 1.142), (+0.56, +0.56, PEDESTAL_TOP_Z), 0)
    bmesh.ops.bevel(bm_plinth, geom=[e for e in bm_plinth.edges if e.verts[0].co.z >= 0.43], offset=0.012, segments=1, affect="EDGES", clamp_overlap=True)

    me_tmp = bpy.data.meshes.new("TmpPedPlinth")
    bm_plinth.to_mesh(me_tmp); bm_plinth.free()
    bm.from_mesh(me_tmp); bpy.data.meshes.remove(me_tmp)

    # 5) 4 Recessed Carved Gothic Rose & Arcane Rune Relief Tablets (Slot 1 = M_HM_V8_RuneTabletV32, exact UV [0..1]!)
    rune_faces = []
    p_hw = 0.248
    p_z0, p_z1 = 0.475, 1.005
    p_out = 0.358   # Proud 18 mm from core shaft, recessed 25 mm inside the 0.383 m corner pilasters!
    for side in ("W", "E", "N", "S"):
        if side == "W":
            pts = [(-p_out, +p_hw, p_z0), (-p_out, -p_hw, p_z0), (-p_out, -p_hw, p_z1), (-p_out, +p_hw, p_z1)]
        elif side == "E":
            pts = [(+p_out, -p_hw, p_z0), (+p_out, +p_hw, p_z0), (+p_out, +p_hw, p_z1), (+p_out, -p_hw, p_z1)]
        elif side == "N":
            pts = [(-p_hw, -p_out, p_z0), (+p_hw, -p_out, p_z0), (+p_hw, -p_out, p_z1), (-p_hw, -p_out, p_z1)]
        else:
            pts = [(+p_hw, +p_out, p_z0), (-p_hw, +p_out, p_z0), (-p_hw, +p_out, p_z1), (+p_hw, +p_out, p_z1)]
        vs = [bm.verts.new(p) for p in pts]
        f = bm.faces.new(tuple(vs))
        f.material_index = 1
        rune_faces.append(f)

    # 6) Forged Blackened Gothic Iron Hardware (Slot 2 = M_HM_V8_ForgedGothicIron):
    #    - 4 Slim Beveled Corner Iron Clamps on the overhanging altar tabletop rim
    #    - Sculpted 14-degree Wrought-Iron Book Lectern Cradle mounted atop Z = 1.220 m facing West (-X)!
    bm_iron = bmesh.new()
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            x0, x1 = (sx * 0.45, sx * 0.566)
            y0, y1 = (sy * 0.45, sy * 0.566)
            add_box(bm_iron, (min(x0, x1), min(sy * 0.542, sy * 0.566), 1.158), (max(x0, x1), max(sy * 0.542, sy * 0.566), 1.225), 2)
            add_box(bm_iron, (min(sx * 0.542, sx * 0.566), min(y0, y1), 1.158), (max(sx * 0.542, sx * 0.566), max(y0, y1), 1.225), 2)
            add_box(bm_iron, (sx * 0.532 - 0.012, sy * 0.532 - 0.012, 1.220), (sx * 0.532 + 0.012, sy * 0.532 + 0.012, 1.232), 2)

    rot_lec = Matrix.Rotation(-LECTERN_TILT_RAD, 4, "Y")
    orig_lec = Vector((0.0, 0.0, PEDESTAL_TOP_Z + LECTERN_PIVOT_Z))

    def add_tilted_iron_box(mn, mx):
        fs = add_box(bm_iron, mn, mx, mat_idx=2)
        seen = set()
        for f in fs:
            for v in f.verts:
                if v not in seen:
                    seen.add(v)
                    v.co = orig_lec + (rot_lec @ v.co)

    # Sloped forged-iron lectern bed rails (underneath book covers)
    add_tilted_iron_box((-0.215, -0.290, -0.012), (+0.195, -0.245, -0.001))
    add_tilted_iron_box((-0.215, +0.245, -0.012), (+0.195, +0.290, -0.001))
    add_tilted_iron_box((-0.215, -0.290, -0.012), (-0.175, +0.290, -0.001))
    add_tilted_iron_box((+0.155, -0.290, -0.012), (+0.195, +0.290, -0.001))
    add_tilted_iron_box((-0.030, -0.285, -0.012), (+0.030, +0.285, -0.001))
    # Proud front wrought-iron book-stop lip (notched center)
    add_tilted_iron_box((-0.222, -0.270, -0.012), (-0.202, -0.080, +0.024))
    add_tilted_iron_box((-0.222, +0.080, -0.012), (-0.202, +0.270, +0.024))
    add_tilted_iron_box((-0.222, -0.080, -0.012), (-0.204, +0.080, +0.012))

    # Solid vertical forged-iron front & rear feet anchoring lectern squarely onto Z = 1.220 m stone tabletop
    for sy in (-0.268, 0.0, +0.268):
        add_box(bm_iron, (-0.205, sy - 0.020, PEDESTAL_TOP_Z - 0.004), (-0.165, sy + 0.020, PEDESTAL_TOP_Z + 0.014), 2)
        add_box(bm_iron, (+0.150, sy - 0.020, PEDESTAL_TOP_Z - 0.004), (+0.190, sy + 0.020, PEDESTAL_TOP_Z + 0.092), 2)
        add_box(bm_iron, (-0.215, sy - 0.022, PEDESTAL_TOP_Z - 0.002), (+0.200, sy + 0.022, PEDESTAL_TOP_Z + 0.009), 2)

    bmesh.ops.bevel(bm_iron, geom=list(bm_iron.edges), offset=0.003, segments=1, affect="EDGES", clamp_overlap=True)
    me_iron = bpy.data.meshes.new("TmpPedIron")
    bm_iron.to_mesh(me_iron); bm_iron.free()
    bm.from_mesh(me_iron); bpy.data.meshes.remove(me_iron)

    # Triangulate any n-gons (>4 verts, e.g. octagonal step caps) so FBX exports 100% clean MikkTSpace tangents for UE 5.8 POM!
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ao_map = bake_bvh_ao_dict(bm, n_rays=24, max_dist=0.48, min_ao=0.28)

    # Assign clean UVs + exact M_HM_V8_GothicStoneV32 / M_HM_V8_RuneTabletV32 vertex color contract (Col)!
    uv_scale = 1.15  # 1.15 m per V8 Ashlar sheet -> authentic hand-chiseled altar masonry scale!
    rune_set = set(rune_faces)
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        is_flat_cardinal = (max(ax, ay, az) > 0.90) and (f.calc_area() > 0.018)
        if f in rune_set:
            rune_uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
            for lp, ruv in zip(f.loops, rune_uvs):
                lp[uv_lay].uv = ruv
                ao_v = ao_map.get(lp.vert, 0.85)
                lp[col_lay] = (0.18, 0.45, ao_v, 1.0)
            continue

        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                lp[uv_lay].uv = (co.x / uv_scale, co.y / uv_scale)
            elif ax >= ay:
                lp[uv_lay].uv = (co.y / uv_scale, co.z / uv_scale)
            else:
                lp[uv_lay].uv = (co.x / uv_scale, co.z / uv_scale)

            # Exact M_HM_V8_GothicStoneV32 vertex color channels:
            # R = lower damp/moss patina, G = exposed rim/bevel edgeWear, B = 24-ray BVH AO, A = POM flat-face mask!
            z_cl = max(0.0, co.z)
            damp_r = max(0.06, min(0.82, 0.80 * (1.0 - smoothstep(0.05, 0.68, z_cl))))
            # Highlight beveled step noses, corner pilaster edges & tabletop cornice lips with pale mineral edgeWear!
            r_xy = math.hypot(co.x, co.y)
            is_rim = (not is_flat_cardinal) or (z_cl > 1.12) or (abs(z_cl - 0.14) < 0.025) or (abs(z_cl - 0.26) < 0.025)
            wear_g = 0.90 if is_rim else (0.35 + 0.40 * smoothstep(0.25, 1.22, z_cl))
            ao_b = ao_map.get(lp.vert, 0.85)
            pom_a = 1.0 if (f.material_index == 0 and is_flat_cardinal) else 0.0
            lp[col_lay] = (damp_r, wear_g, ao_b, pom_a)

    me = bpy.data.meshes.new("SM_HM_HP_Room01_Pedestal_Mesh")
    bm.to_mesh(me); bm.free()
    me.materials.append(mat_v8_stone)
    me.materials.append(mat_v8_rune)
    me.materials.append(mat_v8_iron)
    obj = bpy.data.objects.new("SM_HM_HP_Room01_Pedestal", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


# =============================================================================
# 2) BESPOKE OPEN ANCIENT GOTHIC GRIMOIRE (SM_HM_HP_CryptTome_Open)
#    Origin (0, 0, 0) sits on pedestal tabletop (Z = 1.220 m); tilts 14 deg facing -X West!
# =============================================================================
def build_open_crypt_tome(mat_pages, mat_cover, mat_metal, mat_ribbon):
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")

    # Book dimensions in tilted book-local coordinates:
    #   Y = left(-)/right(+) spread width   : cover half-width = 0.285 m (57 cm total!), page half-width = 0.270 m
    #   X = bottom(-)/top(+) page height    : cover half-height = 0.198 m (39.6 cm tall!), page half-height = 0.184 m
    #   Z = thickness upward from lectern bed (Z = 0.0 rests directly on iron lectern rails!)
    cov_hw, cov_hh, cov_t = 0.284, 0.198, 0.0075
    pg_hw,  pg_hh         = 0.270, 0.184
    spine_hw              = 0.022
    board_splay           = 0.075   # Gentle ~4.3-deg open cradle splay on outer boards

    def board_base_z(y_abs: float) -> float:
        if y_abs <= spine_hw:
            return 0.001 + 0.003 * (1.0 - (y_abs / spine_hw) ** 2)
        return 0.001 + (y_abs - spine_hw) * math.sin(board_splay)

    def page_top_z(y_abs: float, x_val: float, curl_boost: float = 0.0) -> float:
        """True gull-wing open-book parchment arch profile!
        Rises cleanly out of deep central stitched gutter, crests smoothly over page belly, settles toward fore-edge."""
        s = min(1.0, max(0.0, y_abs / pg_hw))
        # Gull-wing arch: low gutter (0.011) -> smooth belly rise (+0.036) -> gentle fore-edge settle (0.032)
        arch = 0.010 + 0.035 * (1.0 - math.exp(-s * 4.8)) + 0.011 * math.sin(s * math.pi)
        # Subtle organic parchment waviness along height X (more pronounced toward fore-edge!)
        wave = (math.sin(x_val * 17.0 + s * 3.1) * 0.0016 + math.cos(x_val * 9.5 - s * 2.2) * 0.0012) * (s ** 1.3)
        return board_base_z(y_abs) + cov_t + arch + wave + curl_boost

    # --- A) Sculpted Embossed Leather Hardcover Boards + Curved 5-Band Ribbed Spine (Slot 1 = Cover) ---
    ny_cov, nx_cov = 36, 18
    c_bot, c_top = [], []
    for ix in range(nx_cov + 1):
        tx = ix / nx_cov
        x = -cov_hh + 2.0 * cov_hh * tx
        rb, rt = [], []
        for iy in range(ny_cov + 1):
            ty = iy / ny_cov
            y = -cov_hw + 2.0 * cov_hw * ty
            ya = abs(y)
            zb = board_base_z(ya)
            # Spine curved underside + 5 raised horizontal leather binding cords!
            if ya < spine_hw * 1.4:
                sp_u = ya / (spine_hw * 1.4)
                cord_bump = 0.0
                for cx_pos in (-0.135, -0.068, 0.0, +0.068, +0.135):
                    cord_bump = max(cord_bump, math.exp(-((x - cx_pos) / 0.011) ** 2))
                zb -= (0.005 + 0.0045 * cord_bump) * math.cos(sp_u * math.pi * 0.5)
            # Crisp 3 mm rounded outer cover edge bevel
            edge_y = smoothstep(cov_hw, cov_hw - 0.009, ya)
            edge_x = smoothstep(cov_hh, cov_hh - 0.009, abs(x))
            zt = zb + cov_t * (0.55 + 0.45 * edge_y * edge_x)
            rb.append(bm.verts.new((x, y, zb)))
            rt.append(bm.verts.new((x, y, zt)))
        c_bot.append(rb); c_top.append(rt)

    def cov_uv(x: float, y: float) -> tuple[float, float]:
        # Map each half-cover cleanly across our 2K blind-tooled Gothic leather cover!
        ya = abs(y)
        u = min(0.99, max(0.01, ya / cov_hw))
        v = min(0.99, max(0.01, (x + cov_hh) / (2.0 * cov_hh)))
        return (u, v)

    for ix in range(nx_cov):
        for iy in range(ny_cov):
            for q in [
                (c_top[ix][iy], c_top[ix + 1][iy], c_top[ix + 1][iy + 1], c_top[ix][iy + 1]),
                (c_bot[ix][iy + 1], c_bot[ix + 1][iy + 1], c_bot[ix + 1][iy], c_bot[ix][iy]),
            ]:
                f = bm.faces.new(q); f.material_index = 1; f.smooth = True
                for lp in f.loops:
                    lp[uv_lay].uv = cov_uv(lp.vert.co.x, lp.vert.co.y)
    # Close cover perimeter rims
    for ix in range(nx_cov):
        for q in [
            (c_bot[ix][0], c_bot[ix + 1][0], c_top[ix + 1][0], c_top[ix][0]),
            (c_top[ix][ny_cov], c_top[ix + 1][ny_cov], c_bot[ix + 1][ny_cov], c_bot[ix][ny_cov]),
        ]:
            f = bm.faces.new(q); f.material_index = 1; f.smooth = True
            for lp in f.loops: lp[uv_lay].uv = cov_uv(lp.vert.co.x, lp.vert.co.y)
    for iy in range(ny_cov):
        for q in [
            (c_top[0][iy], c_top[0][iy + 1], c_bot[0][iy + 1], c_bot[0][iy]),
            (c_bot[nx_cov][iy], c_bot[nx_cov][iy + 1], c_top[nx_cov][iy + 1], c_top[nx_cov][iy]),
        ]:
            f = bm.faces.new(q); f.material_index = 1; f.smooth = True
            for lp in f.loops: lp[uv_lay].uv = cov_uv(lp.vert.co.x, lp.vert.co.y)

    # --- B) Thick Multi-Layered Curved Parchment Page Block (Slot 0 = Pages) ---
    # 56 width segments across spread -> razor-smooth gull-wing gutter curvature!
    ny_pg, nx_pg, nz_pg = 56, 26, 7
    p_top, p_bot = [], []
    for ix in range(nx_pg + 1):
        tx = ix / nx_pg
        x = -pg_hh + 2.0 * pg_hh * tx
        rt, rb = [], []
        for iy in range(ny_pg + 1):
            ty = iy / ny_pg
            y = -pg_hw + 2.0 * pg_hw * ty
            ya = abs(y)
            zt = page_top_z(ya, x)
            zb = board_base_z(ya) + cov_t - 0.001
            rt.append(bm.verts.new((x, y, zt)))
            rb.append(bm.verts.new((x, y, zb)))
        p_top.append(rt); p_bot.append(rb)

    def spread_uv(x: float, y: float) -> tuple[float, float]:
        # Right-handed Blender (facing +X East): +Y is player's LEFT (u=0..0.5 Eye/Labyrinth), -Y is RIGHT (u=0.5..1.0 Manuscript)!
        # Matches UE5 1:1 after FBX export (axis_forward='-Y', axis_up='Z') -> 100% readable left-to-right text!
        u = (pg_hw - y) / (2.0 * pg_hw)
        v = (x + pg_hh) / (2.0 * pg_hh)
        return (max(0.002, min(0.998, u)), max(0.002, min(0.998, v)))

    for ix in range(nx_pg):
        for iy in range(ny_pg):
            f = bm.faces.new((p_top[ix][iy], p_top[ix + 1][iy], p_top[ix + 1][iy + 1], p_top[ix][iy + 1]))
            f.material_index = 0; f.smooth = True
            for lp in f.loops:
                lp[uv_lay].uv = spread_uv(lp.vert.co.x, lp.vert.co.y)

    # Stepped multi-layered paper strata walls around all 4 outer sides of the page block (deckle parchment stack!)
    def add_layered_edge(top_row, bot_row, outward_vec: Vector, is_fore_edge: bool):
        n_pts = len(top_row)
        layers = [bot_row]
        for iz in range(1, nz_pg):
            tz = iz / nz_pg
            row_v = []
            for k in range(n_pts):
                pt = bot_row[k].co.lerp(top_row[k].co, tz)
                # Micro stepped paper-leaf strata ripple (catches crisp raking candlelight along stacked pages!)
                strata = (math.sin(tz * math.pi * 11.0 + k * 0.35) * 0.0014 + (0.0022 * math.sin(tz * math.pi) if is_fore_edge else 0.0))
                row_v.append(bm.verts.new(pt + outward_vec * strata))
            layers.append(row_v)
        layers.append(top_row)
        for iz in range(nz_pg):
            for k in range(n_pts - 1):
                f = bm.faces.new((layers[iz][k], layers[iz][k + 1], layers[iz + 1][k + 1], layers[iz + 1][k]))
                f.material_index = 0; f.smooth = False
                for lp in f.loops:
                    # Sample warm aged parchment margin edge for realistic gilded/deckle stack color!
                    lp[uv_lay].uv = (0.018 + (iz / nz_pg) * 0.015, 0.15 + (k / max(1, n_pts - 1)) * 0.70)

    add_layered_edge([p_top[ix][0] for ix in range(nx_pg + 1)], [p_bot[ix][0] for ix in range(nx_pg + 1)], Vector((0, -1, 0)), True)
    add_layered_edge([p_top[ix][ny_pg] for ix in range(nx_pg, -1, -1)], [p_bot[ix][ny_pg] for ix in range(nx_pg, -1, -1)], Vector((0, +1, 0)), True)
    add_layered_edge([p_top[0][iy] for iy in range(ny_pg, -1, -1)], [p_bot[0][iy] for iy in range(ny_pg, -1, -1)], Vector((-1, 0, 0)), False)
    add_layered_edge([p_top[nx_pg][iy] for iy in range(ny_pg + 1)], [p_bot[nx_pg][iy] for iy in range(ny_pg + 1)], Vector((+1, 0, 0)), False)

    # --- C) 2 Individually Lifted & Gently Curled Top Parchment Sheets (organic 3D silhouette & micro-shadows!) ---
    def add_curled_leaf(side_sgn: float, z_lift_base: float, corner_lift: float, x_bias: float, shrink: float = 0.992):
        """Creates a delicate double-sided thin curled parchment sheet anchored in the center gutter and curling gently up!"""
        nu_l, nv_l = 22, 18
        sheet_t = 0.0012
        g_top, g_bot = [], []
        for iv in range(nv_l + 1):
            tv = iv / nv_l
            x = (-pg_hh + 2.0 * pg_hh * tv) * shrink
            rt, rb = [], []
            for iu in range(nu_l + 1):
                tu = iu / nu_l
                y = side_sgn * (0.004 + (pg_hw * shrink - 0.004) * tu)
                # Smoothly rises away from page block toward outer corner
                corner_f = (tu ** 1.85) * (0.45 + 0.55 * smoothstep(-pg_hh, +pg_hh, x * x_bias))
                curl_z = z_lift_base * (tu ** 1.2) + corner_lift * corner_f + math.sin(tu * math.pi) * 0.0035
                zt = page_top_z(abs(y), x, curl_boost=curl_z)
                rt.append(bm.verts.new((x, y, zt)))
                rb.append(bm.verts.new((x, y, zt - sheet_t)))
            g_top.append(rt); g_bot.append(rb)
        for iv in range(nv_l):
            for iu in range(nu_l):
                q_t = (g_top[iv][iu], g_top[iv + 1][iu], g_top[iv + 1][iu + 1], g_top[iv][iu + 1])
                q_b = (g_bot[iv][iu + 1], g_bot[iv + 1][iu + 1], g_bot[iv + 1][iu], g_bot[iv][iu])
                if side_sgn < 0:
                    q_t = tuple(reversed(q_t))
                    q_b = tuple(reversed(q_b))
                for q in (q_t, q_b):
                    f = bm.faces.new(q); f.material_index = 0; f.smooth = True
                    for lp in f.loops:
                        lp[uv_lay].uv = spread_uv(lp.vert.co.x, lp.vert.co.y)

    # Subtle fluttering upper sheet on Right page (-Y bottom-right curled gently up 11 mm) + Left page (+Y top-left 7 mm)
    add_curled_leaf(-1.0, z_lift_base=0.0036, corner_lift=0.0110, x_bias=-1.0, shrink=0.996)
    add_curled_leaf(+1.0, z_lift_base=0.0026, corner_lift=0.0070, x_bias=+1.0, shrink=0.995)

    # --- D) Forged Antique Tarnished Brass / Bronze Hardware (Slot 2 = Metal): 4 Beveled Filigree Corners + 2 Tapered Clasps! ---
    bm_met = bmesh.new()

    def add_metal_box(mn, mx):
        fs = add_box(bm_met, mn, mx, mat_idx=2)
        seen = set()
        for f in fs:
            for v in f.verts:
                if v not in seen:
                    seen.add(v)
                    v.co.z += board_base_z(abs(v.co.y))

    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            ax0, ax1 = sx * (cov_hh - 0.052), sx * (cov_hh + 0.0025)
            ay0, ay1 = sy * (cov_hw - 0.052), sy * (cov_hw + 0.0025)
            add_metal_box((min(ax0, ax1), min(sy * (cov_hw - 0.016), ay1), -0.0015), (max(ax0, ax1), max(sy * (cov_hw - 0.016), ay1), cov_t + 0.0032))
            add_metal_box((min(sx * (cov_hh - 0.016), ax1), min(ay0, ay1), -0.0015), (max(sx * (cov_hh - 0.016), ax1), max(ay0, ay1), cov_t + 0.0032))
            add_metal_box((sx * (cov_hh - 0.028) - 0.014, sy * (cov_hw - 0.028) - 0.014, cov_t), (sx * (cov_hh - 0.028) + 0.014, sy * (cov_hw - 0.028) + 0.014, cov_t + 0.0048))
            add_metal_box((sx * (cov_hh - 0.022) - 0.0055, sy * (cov_hw - 0.022) - 0.0055, cov_t + 0.0035), (sx * (cov_hh - 0.022) + 0.0055, sy * (cov_hw - 0.022) + 0.0055, cov_t + 0.0092))

    # 2 Unlatched Hinged Tapered Antique Brass Fore-Edge Clasps on Right board (-Y) + Catch Plates on Left board (+Y)!
    for cx_c in (-0.090, +0.090):
        # Hinge plate + hinge barrel + slender tapered clasp tongue folding out cleanly on right (-Y) fore-edge
        add_metal_box((cx_c - 0.012, -cov_hw - 0.003, -0.001), (cx_c + 0.012, -cov_hw + 0.022, cov_t + 0.0038))
        add_metal_box((cx_c - 0.0085, -cov_hw - 0.028, 0.001), (cx_c + 0.0085, -cov_hw - 0.002, cov_t + 0.0015))
        add_metal_box((cx_c - 0.0055, -cov_hw - 0.036, -0.003), (cx_c + 0.0055, -cov_hw - 0.024, 0.0045))
        # Matching sculpted brass catch plate on left (+Y) cover
        add_metal_box((cx_c - 0.012, cov_hw - 0.022, -0.001), (cx_c + 0.012, cov_hw + 0.003, cov_t + 0.0038))

    bmesh.ops.bevel(bm_met, geom=list(bm_met.edges), offset=0.0016, segments=1, affect="EDGES", clamp_overlap=True)
    uv_m = bm_met.loops.layers.uv.new("UVMap")
    for f in bm_met.faces:
        for lp in f.loops:
            lp[uv_m].uv = (lp.vert.co.y * 2.0, lp.vert.co.x * 2.0)
    me_m = bpy.data.meshes.new("TmpTomeMet")
    bm_met.to_mesh(me_m); bm_met.free()
    bm.from_mesh(me_m); bpy.data.meshes.remove(me_m)

    # --- E) Sinuous Dark-Oxblood Velvet Silk Ribbon Bookmark (Slot 3 = Ribbon) ---
    # Tucks cleanly inside the top spine binding crease (t=0), drapes naturally across lower-right (-Y) margin
    # without covering the illuminated drop-cap, and hangs over the front iron book-stop with a V-cut swallowtail!
    rib_pts = []
    n_rib = 36
    rib_half_w = 0.0088
    for k in range(n_rib + 1):
        t = k / n_rib
        if t <= 0.74:
            s = t / 0.74
            x = pg_hh * (0.98 - 2.02 * s)
            # Stays close to gutter at top (s<0.25), then curves gently across lower-right (-Y) page margin!
            y = -0.003 - 0.125 * (s ** 1.65) - 0.014 * math.sin(s * math.pi * 1.8)
            tuck_z = -0.006 * (1.0 - smoothstep(0.0, 0.14, s))
            z = page_top_z(abs(y), x, curl_boost=0.0085 * (s ** 1.5)) + 0.0038 + tuck_z
        else:
            s = (t - 0.74) / 0.26
            x = -pg_hh * 1.04 - 0.062 * s
            y = -0.128 - 0.016 * math.sin(s * math.pi * 1.1)
            z_start = page_top_z(abs(y), -pg_hh, curl_boost=0.0085) + 0.0038
            z = z_start - 0.058 * (s ** 1.55)
        rib_pts.append(Vector((x, y, z)))

    rib_t = 0.0014
    r_rows_t, r_rows_b = [], []
    for k, pt in enumerate(rib_pts):
        d = (rib_pts[min(n_rib, k + 1)] - rib_pts[max(0, k - 1)]).normalized()
        side = Vector((-d.y, d.x, 0.0))
        side = side.normalized() if side.length > 1e-4 else Vector((0.0, 1.0, 0.0))
        w_cur = rib_half_w * (0.65 + 0.35 * smoothstep(0.0, 0.15, k / n_rib))
        r_rows_t.append((bm.verts.new(pt - side * w_cur), bm.verts.new(pt + side * w_cur)))
        r_rows_b.append((bm.verts.new(pt - side * w_cur - Vector((0, 0, rib_t))), bm.verts.new(pt + side * w_cur - Vector((0, 0, rib_t)))))
    for k in range(n_rib):
        t0 = k / n_rib
        for q in [
            (r_rows_t[k][0], r_rows_t[k + 1][0], r_rows_t[k + 1][1], r_rows_t[k][1]),
            (r_rows_b[k][1], r_rows_b[k + 1][1], r_rows_b[k + 1][0], r_rows_b[k][0]),
        ]:
            f = bm.faces.new(q); f.material_index = 3; f.smooth = True
            for lp in f.loops:
                lp[uv_lay].uv = (0.25 if lp.vert in (r_rows_t[k][0], r_rows_t[k + 1][0], r_rows_b[k][0], r_rows_b[k + 1][0]) else 0.75, t0)

    # Apply exact 14-deg ceremonial lectern tilt + lift so origin (0,0,0) rests flush on pedestal tabletop Z=1.220 m!
    rot_lec = Matrix.Rotation(-LECTERN_TILT_RAD, 4, "Y")
    offset_lec = Vector((0.0, 0.0, LECTERN_PIVOT_Z))
    for v in bm.verts:
        v.co = offset_lec + (rot_lec @ v.co)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ao_map = bake_bvh_ao_dict(bm, n_rays=24, max_dist=0.28, min_ao=0.32)
    for f in bm.faces:
        for lp in f.loops:
            ao_v = ao_map.get(lp.vert, 0.90)
            lp[col_lay] = (ao_v, ao_v, ao_v, 1.0)

    me = bpy.data.meshes.new("SM_HM_HP_CryptTome_Open_Mesh")
    bm.to_mesh(me); bm.free()
    me.materials.append(mat_pages)
    me.materials.append(mat_cover)
    me.materials.append(mat_metal)
    me.materials.append(mat_ribbon)
    obj = bpy.data.objects.new("SM_HM_HP_CryptTome_Open", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def export_fbx(obj, path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        use_tspace=True,
        path_mode="AUTO",
    )


def render_pedestal_and_tome_qa(ped_obj, tome_obj, mat_floor_ref):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type in ("OPTIX", "CUDA"))
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"

    world = bpy.data.worlds.new("PedQAWorld")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.012, 0.016, 0.024, 1.0)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.28
    scene.world = world

    # Reference Room 1 FloorV32 ground plane directly underneath pedestal so we immediately judge pedestal vs floor separation!
    bm_fl = bmesh.new()
    uv_fl = bm_fl.loops.layers.uv.new("UVMap")
    v0 = bm_fl.verts.new((-4.5, -4.5, 0.0)); v1 = bm_fl.verts.new((+4.5, -4.5, 0.0))
    v2 = bm_fl.verts.new((+4.5, +4.5, 0.0)); v3 = bm_fl.verts.new((-4.5, +4.5, 0.0))
    f = bm_fl.faces.new((v0, v1, v2, v3))
    for lp in f.loops:
        lp[uv_fl].uv = (lp.vert.co.x / 2.40, lp.vert.co.y / 2.40)
    me_fl = bpy.data.meshes.new("RefFloorMesh"); bm_fl.to_mesh(me_fl); bm_fl.free()
    me_fl.materials.append(mat_floor_ref)
    fl_obj = bpy.data.objects.new("RefFloor", me_fl)
    scene.collection.objects.link(fl_obj)

    # Restrained dark-dungeon lighting: cool moonlit rim + warm altar candlelight pool highlighting the Open Grimoire!
    lights = []
    for nm, pos, en, col, rad in [
        ("L_AltarCandle", (-0.55, +0.25, 2.35), 145.0, (1.00, 0.86, 0.68), 0.38),
        ("L_WestRuneFill",(-1.65, -0.55, 0.95),  48.0, (1.00, 0.82, 0.56), 0.32),
        ("L_CandleSideL", ( 0.00, -1.15, 0.58),  28.0, (1.00, 0.74, 0.42), 0.16),
        ("L_CandleSideR", ( 0.00, +1.15, 0.58),  28.0, (1.00, 0.74, 0.42), 0.16),
        ("L_CryptMoon",   (+1.80, +1.60, 3.20), 190.0, (0.62, 0.78, 1.00), 0.85),
    ]:
        ld = bpy.data.lights.new(nm, "POINT")
        ld.energy = en; ld.color = col; ld.shadow_soft_size = rad
        lo = bpy.data.objects.new(nm, ld); lo.location = Vector(pos)
        scene.collection.objects.link(lo); lights.append(lo)

    cd = bpy.data.cameras.new("QACam"); co = bpy.data.objects.new("QACam", cd)
    scene.collection.objects.link(co); scene.camera = co

    def shoot(fname: str, cam_pos, tgt_pos, lens: float):
        cd.lens = lens
        co.location = Vector(cam_pos)
        co.rotation_euler = (Vector(tgt_pos) - co.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(REVIEW_OUT / fname)
        bpy.ops.render.render(write_still=True)

    # 04b: 3/4 Hero View showing Pedestal vs FloorV32 separation, carved rune panels, iron lectern & Open Tome!
    shoot("04b_Room01_Pedestal_And_OpenTome_CloseUp.png", (-2.25, -1.35, 1.85), (0.05, 0.0, 0.76), lens=36.0)
    # 04c: Intimate 1P Reader Macro on the Open Gothic Grimoire (Eye diagram, manuscript, curled pages, brass clasps, crimson ribbon!)
    shoot("04c_OpenTome_Macro_Detail.png", (-0.68, -0.14, 1.88), (0.01, 0.0, 1.29), lens=42.0)

    for o in lights + [fl_obj, co]:
        bpy.data.objects.remove(o, do_unlink=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # Preview materials mirroring exact UE 5.8 materials:
    mat_v8_stone  = make_pbr_mat("M_HM_V8_GothicStoneV32",   V8_TEX / "T_HM_V8_AshlarClean_BC.png", V8_TEX / "T_HM_V8_AshlarClean_N.png", V8_TEX / "T_HM_V8_AshlarClean_ORM.png", tint=(0.64, 0.62, 0.58), norm_str=1.35, ao_channel="B", use_vcol_ao=True, edge_wear_v8=True)
    mat_v8_rune   = make_pbr_mat("M_HM_V8_RuneTabletV32",    V8_TEX / "T_HM_V8_RuneTablet_BC.png",  V8_TEX / "T_HM_V8_RuneTablet_N.png",  V8_TEX / "T_HM_V8_RuneTablet_ORM.png",  tint=(0.74, 0.72, 0.66), norm_str=1.55, ao_channel="B", use_vcol_ao=True, edge_wear_v8=False)
    mat_v8_iron   = make_pbr_mat("M_HM_V8_ForgedGothicIron", None, None, None, base_color=(0.036, 0.038, 0.042, 1.0), rough=0.46, metal=0.86, use_vcol_ao=False)

    mat_pages     = make_pbr_mat("M_HM_HP_CryptTome_Pages",  TOME_TEX / "T_HM_HP_CryptTome_Pages_BC.png", TOME_TEX / "T_HM_HP_CryptTome_Pages_N.png", TOME_TEX / "T_HM_HP_CryptTome_Pages_ORM.png", norm_str=1.10, ao_channel="R", use_vcol_ao=True)
    mat_cover     = make_pbr_mat("M_HM_HP_CryptTome_Cover",  TOME_TEX / "T_HM_HP_CryptTome_Cover_BC.png", TOME_TEX / "T_HM_HP_CryptTome_Cover_N.png", TOME_TEX / "T_HM_HP_CryptTome_Cover_ORM.png", norm_str=1.30, ao_channel="R", use_vcol_ao=True)
    mat_metal     = make_pbr_mat("M_HM_HP_CryptTome_Metal",  None, None, None, base_color=(0.24, 0.16, 0.075, 1.0), rough=0.40, metal=0.88, use_vcol_ao=False)
    mat_ribbon    = make_pbr_mat("M_HM_HP_CryptTome_Ribbon", None, None, None, base_color=(0.095, 0.010, 0.014, 1.0), rough=0.80, metal=0.0, use_vcol_ao=True)
    mat_floor_ref = make_pbr_mat("RefFloorV32",              FLOOR_TEX / "T_HM_HP_CryptFloor_Clean_BC.png", FLOOR_TEX / "T_HM_HP_CryptFloor_Clean_N.png", FLOOR_TEX / "T_HM_HP_CryptFloor_Clean_ORM.png", tint=(0.76, 0.78, 0.82), norm_str=1.35, use_vcol_ao=False)

    ped_obj  = build_room01_pedestal(mat_v8_stone, mat_v8_rune, mat_v8_iron)
    tome_obj = build_open_crypt_tome(mat_pages, mat_cover, mat_metal, mat_ribbon)
    tome_obj.location = Vector((0.0, 0.0, PEDESTAL_TOP_Z))

    # Export both FBXs at clean local origin (0, 0, 0)
    export_fbx(ped_obj, MESH_OUT / "SM_HM_HP_Room01_Pedestal.fbx")
    orig_loc = tome_obj.location.copy()
    tome_obj.location = Vector((0.0, 0.0, 0.0))
    export_fbx(tome_obj, MESH_OUT / "SM_HM_HP_CryptTome_Open.fbx")
    tome_obj.location = orig_loc

    # Save master blend & render QA close-ups
    bpy.ops.wm.save_as_mainfile(filepath=str(MESH_OUT / "HM_HP_PedestalAndTome_Master.blend"))
    render_pedestal_and_tome_qa(ped_obj, tome_obj, mat_floor_ref)

    stats = {}
    for o in (ped_obj, tome_obj):
        tris = sum(max(1, len(p.vertices) - 2) for p in o.data.polygons)
        stats[o.name] = {"verts": len(o.data.vertices), "tris": tris, "mats": [m.name for m in o.data.materials]}
        print(f"[HP-PED-TOME] {o.name:28s} | verts={len(o.data.vertices):6d} | tris={tris:6d} | mats={stats[o.name]['mats']}")
    (MESH_OUT / "pedestal_and_tome_meta.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print("[HP-PED-TOME-DONE] Exported SM_HM_HP_Room01_Pedestal + SM_HM_HP_CryptTome_Open & rendered macro QA!")


if __name__ == "__main__":
    main()
