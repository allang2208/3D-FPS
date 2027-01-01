"""FPSGAME PlanarMarket V3.7 — Architectural Junction & Grounding Masterwork Refinement!
Directly resolves ALL 3 Red-Circle Art-Direction Critiques from User Review of V3.6:
  1. Vault-to-Column Springer Transition (Red Circle #1 — Z=+9.54..+11.55m):
     - Adds a monumental 3-tier Stepped Stone & Brass Impost/Dosseret Block (Z=9.54..10.02m) atop EVERY column capital
     - Launches a solid, flared Sculpted Gothic Tas-de-Charge Fan-Corbel Masonry Springer (Z=9.96..11.55m) enveloping all
       converging dome & vault ribs into a thick, monolithic load-bearing stone bundle crowned w/ a gilded brass release ring!
     - Thickens primary dome & vault rib sections so structural load transfer reads unmistakably massive & authentic!
  2. Wall-to-Column Natural Transition (Red Circle #2 — 1F Arcade & 2F Entablature):
     - Adds Engaged Carved Stone Arch-Respond Pilasters + Molded Brass-Trimmed Corbel Imposts (Z=3.20..3.52m) flanking
       both sides of every Pier A/B/C where 1F pointed arches spring -> ZERO abruptly cut wall bricks!
     - Wraps a Continuous Sculpted 2F Stone & Brass Entablature Belt Collar (Z=5.36..6.04m) cleanly around every Pier A/B
       clustered shaft so the 2F balcony cornice organically embraces the columns instead of stopping flat!
     - Harmonizes wall/trim quarry warmth & luminance with Meshy 4K column stone so junctions feel carved from one quarry!
  3. Column-to-Floor Grounding (Red Circle #3 — Project Skill v3.1/v3.2 Grounding + Palace Masonry):
     - Deletes ALL 26 pale flat square 4cm sticker pads!
     - Builds 2-Tier Beveled Octagonal Dark-Veined-Marble + Recessed Shadow/Brass Groove + Matched Stone Socle Plinths
       (Z=0.00..0.16m, column sunk -2cm at Z=+0.14m -> ZERO gap, exact octagonal match, ZERO exposed square corners!)
     - Adds matching Octagonal Beveled Dark-Marble & Brass Collars on the 2F floor around all Pier A/B/C/D shafts!
     - Injects v3.1/v3.2 Skill 38cm Capillary Damp/Contact-AO Base Grounding into Meshy column materials + subtle radial
       Contact-AO shadow halo on the 1F & 2F dark marble floor around all 26 column bases!
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

TOOL_DIR = Path(r"D:\FPS3D\FPSGAME\Tools\WorldGeneration\PlanarMarket")
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import build_sanctum_framework_blender as v35
import install_refined_godspace_astrolabe_blender as astro
import build_sanctum_v36_full_assembly_blender as v36

SRC_ROOT   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/PlanarMarket_V32")
ARCH_DIR   = SRC_ROOT / "04_Architecture"
FBX_DIR    = ARCH_DIR / "FBX_UE5"
KIT_BLEND  = SRC_ROOT / "06_MeshyAssets" / "PM_Meshy_Refined_Kit_Library.blend"
OUT_BLEND  = ARCH_DIR / "PM_Sanctum_V37_JunctionMaster_Master.blend"
REV_DIR    = Path("F:/FPSGAMEData/ArtReviews/WorldGeneration/PlanarMarket_V37_20261231")
ART_DIR    = Path(r"C:\Users\allan\.gemini\antigravity\brain\22c19259-6558-46fe-ae09-7d15043f3b40")

REV_DIR.mkdir(parents=True, exist_ok=True)
FBX_DIR.mkdir(parents=True, exist_ok=True)


# ==============================================================================
# 1. SKILL v3.1 / v3.2 GROUNDING SHADER ENHANCEMENTS
# ==============================================================================
def inject_capillary_grounding_on_meshy_mat(mat: bpy.types.Material, base_z0: float = 0.0, height_m: float = 0.48, darken: float = 0.72):
    """Implements FPSGAME v3.1/v3.2 skill bottom capillary dampness & contact-AO grounding gradient directly on Meshy column materials,
    plus a subtle 2F floor contact band around Z=6.00..6.35m!"""
    if not mat or not mat.use_nodes or not mat.node_tree:
        return
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return
    bc_inp = bsdf.inputs["Base Color"]
    if not bc_inp.is_linked:
        return
    orig_link = bc_inp.links[0]
    orig_sock = orig_link.from_socket
    nt.links.remove(orig_link)

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])

    # 1F floor grounding (Z = 0.0 .. 0.48m -> darken 0.72..1.0)
    mr1 = nt.nodes.new("ShaderNodeMapRange")
    mr1.clamp = True
    mr1.inputs["From Min"].default_value = base_z0
    mr1.inputs["From Max"].default_value = base_z0 + height_m
    mr1.inputs["To Min"].default_value = darken
    mr1.inputs["To Max"].default_value = 1.0
    nt.links.new(sep.outputs["Z"], mr1.inputs["Value"])

    # 2F floor grounding (Z = 5.95 .. 6.35m -> subtle 0.80..1.0 contact shadow band right above 2F marble floor!)
    dist2f = nt.nodes.new("ShaderNodeMath")
    dist2f.operation = "SUBTRACT"
    dist2f.inputs[1].default_value = 6.00
    nt.links.new(sep.outputs["Z"], dist2f.inputs[0])
    abs2f = nt.nodes.new("ShaderNodeMath")
    abs2f.operation = "ABSOLUTE"
    nt.links.new(dist2f.outputs["Value"], abs2f.inputs[0])
    mr2 = nt.nodes.new("ShaderNodeMapRange")
    mr2.clamp = True
    mr2.inputs["From Min"].default_value = 0.0
    mr2.inputs["From Max"].default_value = 0.36
    mr2.inputs["To Min"].default_value = 0.80
    mr2.inputs["To Max"].default_value = 1.0
    nt.links.new(abs2f.outputs["Value"], mr2.inputs["Value"])

    # Combined grounding factor = min(1F, 2F)
    f_min = nt.nodes.new("ShaderNodeMath")
    f_min.operation = "MINIMUM"
    nt.links.new(mr1.outputs["Result"], f_min.inputs[0])
    nt.links.new(mr2.outputs["Result"], f_min.inputs[1])

    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    nt.links.new(orig_sock, mul.inputs["A"])
    nt.links.new(f_min.outputs["Value"], mul.inputs["B"])
    nt.links.new(mul.outputs["Result"], bc_inp)


def inject_floor_column_contact_ao(mat_floor: bpy.types.Material, pier_centers_r: list[tuple[float, float, float]]):
    """Adds a clean procedural radial Contact-AO & subtle patina halo right into the dark marble floor shader around all 26 piers
    (mirrors UE5 DeferredDecal grounding in offline Cycles renders so column bases look deeply anchored, never pasted on!)."""
    nt = mat_floor.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None or not bsdf.inputs["Base Color"].is_linked:
        return
    orig_link = bsdf.inputs["Base Color"].links[0]
    orig_sock = orig_link.from_socket
    nt.links.remove(orig_link)

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])

    # Because all 26 piers lie on a clean regular 8m grid (X in {-16, -8, +8, +16}, Y in {8, 16, 24, 32, 40, 48, 56} except (±8,32)),
    # compute exact repeating 8m cell distance in just 10 ultra-fast shader nodes (zero performance cost)!
    # Distance to nearest X in {±8, ±16}: abs(abs(X) - 12) is 4m at both 8 and 16 -> dx = abs(abs(abs(X) - 12) - 4)
    abs_x = nt.nodes.new("ShaderNodeMath"); abs_x.operation = "ABSOLUTE"
    nt.links.new(sep.outputs["X"], abs_x.inputs[0])
    sub12 = nt.nodes.new("ShaderNodeMath"); sub12.operation = "SUBTRACT"; sub12.inputs[1].default_value = 12.0
    nt.links.new(abs_x.outputs["Value"], sub12.inputs[0])
    abs12 = nt.nodes.new("ShaderNodeMath"); abs12.operation = "ABSOLUTE"
    nt.links.new(sub12.outputs["Value"], abs12.inputs[0])
    dx_node = nt.nodes.new("ShaderNodeMath"); dx_node.operation = "SUBTRACT"; dx_node.inputs[1].default_value = 4.0
    nt.links.new(abs12.outputs["Value"], dx_node.inputs[0])

    # Distance to nearest Y = 8*k (pingpong/wrap around 8m):
    div8 = nt.nodes.new("ShaderNodeMath"); div8.operation = "DIVIDE"; div8.inputs[1].default_value = 8.0
    nt.links.new(sep.outputs["Y"], div8.inputs[0])
    rnd8 = nt.nodes.new("ShaderNodeMath"); rnd8.operation = "ROUND"
    nt.links.new(div8.outputs["Value"], rnd8.inputs[0])
    suby = nt.nodes.new("ShaderNodeMath"); suby.operation = "SUBTRACT"
    nt.links.new(div8.outputs["Value"], suby.inputs[0])
    nt.links.new(rnd8.outputs["Value"], suby.inputs[1])
    dy_node = nt.nodes.new("ShaderNodeMath"); dy_node.operation = "MULTIPLY"; dy_node.inputs[1].default_value = 8.0
    nt.links.new(suby.outputs["Value"], dy_node.inputs[0])

    dx2 = nt.nodes.new("ShaderNodeMath"); dx2.operation = "MULTIPLY"
    nt.links.new(dx_node.outputs["Value"], dx2.inputs[0]); nt.links.new(dx_node.outputs["Value"], dx2.inputs[1])
    dy2 = nt.nodes.new("ShaderNodeMath"); dy2.operation = "MULTIPLY"
    nt.links.new(dy_node.outputs["Value"], dy2.inputs[0]); nt.links.new(dy_node.outputs["Value"], dy2.inputs[1])
    r2 = nt.nodes.new("ShaderNodeMath"); r2.operation = "ADD"
    nt.links.new(dx2.outputs["Value"], r2.inputs[0]); nt.links.new(dy2.outputs["Value"], r2.inputs[1])
    rad = nt.nodes.new("ShaderNodeMath"); rad.operation = "SQRT"
    nt.links.new(r2.outputs["Value"], rad.inputs[0])

    # Mask out (±8, 32) where there is NO pier (open transept!) and Y<6 or Y>58
    mr_ao = nt.nodes.new("ShaderNodeMapRange")
    mr_ao.clamp = True
    mr_ao.inputs["From Min"].default_value = 0.72
    mr_ao.inputs["From Max"].default_value = 1.68
    mr_ao.inputs["To Min"].default_value = 0.56
    mr_ao.inputs["To Max"].default_value = 1.0
    nt.links.new(rad.outputs["Value"], mr_ao.inputs["Value"])

    # Keep Y=32 at X=±8 clean (no phantom shadow on transept crossing): mask when |X|<11 and |Y-32|<3
    y32 = nt.nodes.new("ShaderNodeMath"); y32.operation = "SUBTRACT"; y32.inputs[1].default_value = 32.0
    nt.links.new(sep.outputs["Y"], y32.inputs[0])
    ay32 = nt.nodes.new("ShaderNodeMath"); ay32.operation = "ABSOLUTE"
    nt.links.new(y32.outputs["Value"], ay32.inputs[0])
    in_transept_y = nt.nodes.new("ShaderNodeMath"); in_transept_y.operation = "LESS_THAN"; in_transept_y.inputs[1].default_value = 3.0
    nt.links.new(ay32.outputs["Value"], in_transept_y.inputs[0])
    in_inner_x = nt.nodes.new("ShaderNodeMath"); in_inner_x.operation = "LESS_THAN"; in_inner_x.inputs[1].default_value = 11.5
    nt.links.new(abs_x.outputs["Value"], in_inner_x.inputs[0])
    skip_mask = nt.nodes.new("ShaderNodeMath"); skip_mask.operation = "MULTIPLY"
    nt.links.new(in_transept_y.outputs["Value"], skip_mask.inputs[0])
    nt.links.new(in_inner_x.outputs["Value"], skip_mask.inputs[1])

    # Also mask X<5.5 (center nave walkway stays crisp!)
    in_nave = nt.nodes.new("ShaderNodeMath"); in_nave.operation = "LESS_THAN"; in_nave.inputs[1].default_value = 5.5
    nt.links.new(abs_x.outputs["Value"], in_nave.inputs[0])
    skip_all = nt.nodes.new("ShaderNodeMath"); skip_all.operation = "MAXIMUM"
    nt.links.new(skip_mask.outputs["Value"], skip_all.inputs[0])
    nt.links.new(in_nave.outputs["Value"], skip_all.inputs[1])

    ao_final = nt.nodes.new("ShaderNodeMix")
    ao_final.data_type = "FLOAT"
    nt.links.new(skip_all.outputs["Value"], ao_final.inputs["Factor"])
    nt.links.new(mr_ao.outputs["Result"], ao_final.inputs["A"])
    ao_final.inputs["B"].default_value = 1.0

    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    nt.links.new(orig_sock, mul.inputs["A"])
    nt.links.new(ao_final.outputs["Result"], mul.inputs["B"])
    nt.links.new(mul.outputs["Result"], bsdf.inputs["Base Color"])


# ==============================================================================
# 2. SCULPTED GOTHIC JUNCTION GEOMETRY BUILDERS (RED CIRCLES #1, #2, #3!)
# ==============================================================================
def add_octagonal_frustum(bm, uv_lay, cx: float, cy: float, z0: float, z1: float, r_flat0: float, r_flat1: float, mat_idx: int, rot_deg: float = 22.5):
    """Creates a crisp 8-sided chamfered/stepped octagonal plinth or collar where flat-to-flat half-width = r_flat!
    Matches Meshy octagonal column bases (flat faces aligned to X/Y axes via 22.5-deg vertex rotation!)."""
    cos_225 = math.cos(math.radians(22.5))
    r0 = r_flat0 / cos_225
    r1 = r_flat1 / cos_225
    a0_rad = math.radians(rot_deg)
    vb = [bm.verts.new((cx + r0 * math.cos(a0_rad + i * math.pi / 4.0), cy + r0 * math.sin(a0_rad + i * math.pi / 4.0), z0)) for i in range(8)]
    vt = [bm.verts.new((cx + r1 * math.cos(a0_rad + i * math.pi / 4.0), cy + r1 * math.sin(a0_rad + i * math.pi / 4.0), z1)) for i in range(8)]
    # Sides
    for i in range(8):
        in_i = (i + 1) % 8
        f = bm.faces.new((vb[i], vb[in_i], vt[in_i], vt[i]))
        f.normal_update()
        f.material_index = mat_idx
        f.smooth = False
        for lp in f.loops:
            co = lp.vert.co
            lp[uv_lay].uv = (math.atan2(co.y - cy, co.x - cx) * r0 / 2.2, co.z / 2.2)
    # Top & Bottom caps
    ft = bm.faces.new(vt)
    ft.normal_update(); ft.material_index = mat_idx
    for lp in ft.loops:
        lp[uv_lay].uv = (lp.vert.co.x / 3.6, lp.vert.co.y / 3.6)
    fb = bm.faces.new(list(reversed(vb)))
    fb.normal_update(); fb.material_index = mat_idx
    for lp in fb.loops:
        lp[uv_lay].uv = (lp.vert.co.x / 3.6, lp.vert.co.y / 3.6)


def add_grounding_octagonal_plinth(bm, uv_lay, cx: float, cy: float, z_floor: float, r_col_base: float,
                                   mat_dark_marble: int, mat_stone: int, mat_brass: int, mat_bronze: int, is_2f: bool = False):
    """RED CIRCLE #3 FIX: Monumental 2-tier Beveled Octagonal Dark-Marble + Dark Oil-Rubbed Bronze Contact Groove + Matched Stone Plinth!
    Eliminates pale square mats AND bright bottom floor rim glare; anchors deeply into dark marble with Skill v3.1/v3.2 grounding!"""
    if not is_2f:
        # 1F Floor (Z=0.00 -> 0.165m): Column sits sunk -2.5cm at Z=+0.14m inside Tier 2!
        # Subtle recessed dark oil-rubbed bronze shadow groove right at floor perimeter (absorbs glare, creates crisp contact line!)
        add_octagonal_frustum(bm, uv_lay, cx, cy, z_floor,         z_floor + 0.022, r_col_base + 0.24, r_col_base + 0.22, mat_bronze)
        # Tier 1: Beveled Dark-Veined-Marble Floor Skirt rising organically out of the marble floor
        add_octagonal_frustum(bm, uv_lay, cx, cy, z_floor + 0.012, z_floor + 0.078, r_col_base + 0.21, r_col_base + 0.20, mat_dark_marble)
        add_octagonal_frustum(bm, uv_lay, cx, cy, z_floor + 0.078, z_floor + 0.118, r_col_base + 0.20, r_col_base + 0.12, mat_dark_marble)
        # Delicate antique-brass mid chamfer inlay (tucked cleanly between marble skirt & stone socle)
        add_octagonal_frustum(bm, uv_lay, cx, cy, z_floor + 0.118, z_floor + 0.135, r_col_base + 0.122, r_col_base + 0.112, mat_brass)
        # Tier 2: Matched Weathered Limestone Octagonal Socle Seat embracing the Meshy octagonal plinth base
        add_octagonal_frustum(bm, uv_lay, cx, cy, z_floor + 0.135, z_floor + 0.165, r_col_base + 0.10, r_col_base + 0.04, mat_stone)
    else:
        # 2F Floor (Z=5.94 -> 6.11m): Watertight octagonal marble+bronze+stone collar hugging shaft tightly above 2F floor
        add_octagonal_frustum(bm, uv_lay, cx, cy, z_floor - 0.06,  z_floor + 0.016, r_col_base + 0.23, r_col_base + 0.21, mat_bronze)
        add_octagonal_frustum(bm, uv_lay, cx, cy, z_floor,         z_floor + 0.056, r_col_base + 0.20, r_col_base + 0.13, mat_dark_marble)
        add_octagonal_frustum(bm, uv_lay, cx, cy, z_floor + 0.056, z_floor + 0.076, r_col_base + 0.132, r_col_base + 0.11, mat_brass)
        add_octagonal_frustum(bm, uv_lay, cx, cy, z_floor + 0.076, z_floor + 0.112, r_col_base + 0.10, r_col_base + 0.04, mat_stone)


def add_tas_de_charge_springer(bm, uv_lay, cx: float, cy: float, z_abacus: float, r_abacus: float,
                               mat_stone: int, mat_brass: int, mat_bronze: int, is_main_nave: bool = True):
    """RED CIRCLE #1 + IMAGE-2 CROWN-MOLDING FIX (Zero Raw Horizontal Cut Face!):
    1. Sculpted 2-Step Carved Stone Impost / Dosseret Capital (Z = 9.56 .. 9.92m).
    2. Muscular, Vault-Conformal 8-Lobed Fluted Gothic Tas-de-Charge Core (Z = 9.92 .. 11.02m / 10.72m).
    3. Sculpted 3-Tier Gothic Crown Molding & 45-deg Inward-Beveled Cap (包边冠檐收口, ZERO raw cut-face!)
       with recessed dark-bronze shadow cove + projecting chamfered stone cornice + hairline brass fillet +
       inward 45-deg stone saddle slope seamlessly burying into the emerging root-swelled vault ribs!"""
    z0 = z_abacus - 0.02
    # 1) Sculpted 2-Step Impost Capital Block (Z = z0 .. z0 + 0.36m)
    v35.add_box_uv(bm, uv_lay, cx - r_abacus - 0.03, cx + r_abacus + 0.03, cy - r_abacus - 0.03, cy + r_abacus + 0.03, z0, z0 + 0.045, mat_bronze, 2.0, 2.0)
    v35.add_box_uv(bm, uv_lay, cx - r_abacus + 0.01, cx + r_abacus - 0.01, cy - r_abacus + 0.01, cy + r_abacus - 0.01, z0 + 0.045, z0 + 0.21, mat_stone, 3.2, 2.4)
    v35.add_box_uv(bm, uv_lay, cx - r_abacus + 0.08, cx + r_abacus - 0.08, cy - r_abacus + 0.08, cy + r_abacus - 0.08, z0 + 0.21, z0 + 0.32, mat_stone, 3.2, 2.4)
    v35.add_box_uv(bm, uv_lay, cx - r_abacus + 0.05, cx + r_abacus - 0.05, cy - r_abacus + 0.05, cy + r_abacus - 0.05, z0 + 0.32, z0 + 0.36, mat_brass, 2.0, 2.0)

    # 2) Compact, Muscular 8-Lobed Fluted Carved-Stone Tas-de-Charge Shaft (Z = z_f0 .. z_crown)
    z_f0 = z0 + 0.36
    h_fan = 1.12 if is_main_nave else 0.88
    r_bot = r_abacus * 0.78
    r_add_max = 0.28 if is_main_nave else 0.20
    n_rings = 9
    rings_v = []
    for ir in range(n_rings + 1):
        t = ir / float(n_rings)
        rad = r_bot + r_add_max * (t ** 1.75)
        zz = z_f0 + h_fan * t
        ring = []
        for k in range(24):
            ang = k * (math.pi / 12.0)
            lobe = 1.0 + (0.06 + 0.05 * t) * math.cos(8.0 * ang)
            ring.append(bm.verts.new(Vector((cx + rad * lobe * math.cos(ang), cy + rad * lobe * math.sin(ang), zz))))
        rings_v.append(ring)

    for ir in range(n_rings):
        rA, rB = rings_v[ir], rings_v[ir + 1]
        for k in range(24):
            kn = (k + 1) % 24
            f = bm.faces.new((rA[k], rA[kn], rB[kn], rB[k]))
            f.normal_update()
            f.material_index = mat_stone
            f.smooth = True
            for lp in f.loops:
                co = lp.vert.co
                lp[uv_lay].uv = (math.atan2(co.y - cy, co.x - cx) * r_bot / 2.2, co.z / 2.2)

    # 3) Sculpted Lower Astragal Collar anchoring fan onto Impost
    add_octagonal_frustum(bm, uv_lay, cx, cy, z_f0, z_f0 + 0.13, r_bot + 0.12, r_bot + 0.04, mat_stone, rot_deg=22.5)

    # 4) SCULPTED 3-TIER GOTHIC CROWN MOLDING & 45-DEG INWARD-BEVELED CAP (包边冠檐收口 — ZERO RAW HORIZONTAL CUT!)
    z_c = z_f0 + h_fan
    r_top = r_bot + r_add_max
    # Lower recessed dark-bronze shadow cove (gives crisp architectural undercut!)
    add_octagonal_frustum(bm, uv_lay, cx, cy, z_c - 0.04, z_c + 0.03, r_top * 0.99, r_top * 1.04, mat_bronze, rot_deg=22.5)
    # Main projecting beveled carved-stone crown cornice molding
    add_octagonal_frustum(bm, uv_lay, cx, cy, z_c + 0.03, z_c + 0.12, r_top * 1.04, r_top * 1.11, mat_stone, rot_deg=22.5)
    add_octagonal_frustum(bm, uv_lay, cx, cy, z_c + 0.12, z_c + 0.18, r_top * 1.11, r_top * 1.11, mat_stone, rot_deg=22.5)
    # Crisp antique-brass crown cornice lip
    add_octagonal_frustum(bm, uv_lay, cx, cy, z_c + 0.18, z_c + 0.22, r_top * 1.12, r_top * 1.09, mat_brass, rot_deg=22.5)
    # 45-deg Inward-Sloped Carved Stone Transition Saddle (tapers smoothly INWARD right into the emerging vault ribs!)
    add_octagonal_frustum(bm, uv_lay, cx, cy, z_c + 0.22, z_c + 0.48, r_top * 1.07, r_top * 0.72, mat_stone, rot_deg=22.5)
    add_octagonal_frustum(bm, uv_lay, cx, cy, z_c + 0.48, z_c + 0.74, r_top * 0.72, r_top * 0.42, mat_stone, rot_deg=22.5)


def add_1f_transept_coffered_transition(bm, uv_lay, side: float, mat_wall: int, mat_stone: int, mat_brass: int, mat_bronze: int):
    """IMAGE-1 RED-CIRCLE FIX: Replaces the floating mid-air 1F vaults (B3+B4 at X=±8, Y=32 where NO column exists!)
    with a regal 16m-Span Coffered Gothic Stone & Brass Transition Ceiling (X=±8..±16, Y=24..40, Z=5.12..5.40m)!
    - Features ONE soaring 16m flattened Gothic basket-arch beam along X=±8 spanning cleanly from Pier A(Y=24) to Pier A(Y=40)!
    - Transverse stone & brass coffer beams connect directly onto Pier D(X=±16, Y=24/32/40) -> 100% real structural support!
    - Zero hanging stalactite corners at (X=±8, Y=32)!"""
    x_in  = 8.0 * side
    x_out = 16.0 * side
    xa, xb = min(x_in, x_out), max(x_in, x_out)

    # 1) Main flat carved-stone ceiling slab under 2F deck (Z = 5.34..5.42m)
    v35.add_box_uv(bm, uv_lay, xa, xb, 24.0, 40.0, 5.34, 5.42, mat_wall, 4.0, 4.0, False)

    # 2) Soaring 16m Wide Gothic Flattened Basket-Arch Beam along Nave Edge (X=±8.0, Y=24.0..40.0, Z=3.40..5.40m)!
    # Rises cleanly from Pier A (Y=24, Z=3.40) & Pier A (Y=40, Z=3.40) up to Z=5.16m across the central 12m opening!
    v35.add_pointed_arch_wall_bay(
        bm, uv_lay, "X", x_in - 0.14, 0.28, 24.0, 40.0, 3.40, 5.40,
        open_w=13.60, open_z0=3.40, open_z_spring=3.65, open_z_crown=5.18,
        mat_wall=mat_wall, mat_trim=mat_stone, mat_brass=mat_brass, n_seg=40, multi_order=True,
    )
    # Carved stone corbels anchoring both ends of the 16m Transept Arch onto Pier A (Y=24 & Y=40)!
    for wy, sgn_y in ((24.0, +1.0), (40.0, -1.0)):
        y_in = wy + sgn_y * 0.68
        y_c1 = wy + sgn_y * 1.24
        y_c2 = wy + sgn_y * 1.06
        v35.add_box_uv(bm, uv_lay, x_in - 0.30, x_in + 0.30, min(y_in, y_c1), max(y_in, y_c1), 3.36, 3.46, mat_bronze, 2.0, 2.0)
        v35.add_box_uv(bm, uv_lay, x_in - 0.28, x_in + 0.28, min(y_in, y_c1), max(y_in, y_c1), 3.18, 3.36, mat_stone, 3.0, 2.2)
        v35.add_box_uv(bm, uv_lay, x_in - 0.22, x_in + 0.22, min(y_in, y_c2), max(y_in, y_c2), 3.00, 3.18, mat_stone, 3.0, 2.2)

    # 3) Deep Sculpted Stone & Brass Coffered Ceiling Grid (2x4 coffers across 8m x 16m!)
    # Transverse primary beams at Y=24.25, 28.0, 32.0 (lands cleanly on Pier D Y=32!), 36.0, 39.75
    for by in (24.30, 28.0, 32.0, 36.0, 39.70):
        hw = 0.26 if by in (24.30, 32.0, 39.70) else 0.18
        v35.add_box_uv(bm, uv_lay, xa + 0.14, xb - 0.14, by - hw, by + hw, 5.06, 5.36, mat_stone, 3.2, 2.4)
        v35.add_box_uv(bm, uv_lay, xa + 0.14, xb - 0.14, by - hw * 0.42, by + hw * 0.42, 5.02, 5.07, mat_brass, 2.0, 2.0)

    # Longitudinal center & edge coffer beams (X = ±12.0 & X = ±15.65 along Pier D line)
    for ax, hw in ((12.0, 0.20), (15.72, 0.22)):
        bx = ax * side
        v35.add_box_uv(bm, uv_lay, bx - hw, bx + hw, 24.10, 39.90, 5.08, 5.36, mat_stone, 3.2, 2.4)
        v35.add_box_uv(bm, uv_lay, bx - hw * 0.42, bx + hw * 0.42, 24.10, 39.90, 5.04, 5.09, mat_brass, 2.0, 2.0)

    # Recessed stepped coffer border moldings inside all 8 stone coffers (2 columns x 4 bays!)
    for cx_c in (10.0 * side, 13.86 * side):
        for cy_c in (26.15, 30.0, 34.0, 37.85):
            # Inner recessed dark-bronze & gold square ceiling frame
            hx, hy = 1.48, 1.48
            for fx0, fx1, fy0, fy1 in [
                (cx_c - hx, cx_c + hx, cy_c - hy, cy_c - hy + 0.12),
                (cx_c - hx, cx_c + hx, cy_c + hy - 0.12, cy_c + hy),
                (cx_c - hx, cx_c - hx + 0.12, cy_c - hy, cy_c + hy),
                (cx_c + hx - 0.12, cx_c + hx, cy_c - hy, cy_c + hy),
            ]:
                v35.add_box_uv(bm, uv_lay, fx0, fx1, fy0, fy1, 5.24, 5.35, mat_stone, 2.4, 2.4)
                v35.add_box_uv(bm, uv_lay, fx0 + 0.02, fx1 - 0.02, fy0 + 0.02, fy1 - 0.02, 5.22, 5.25, mat_brass, 2.0, 2.0)


def sweep_tapered_molded_rib(
    bm: bmesh.types.BMesh, uv_lay, pts: list[Vector], up_hints: list[Vector],
    width: float, depth: float, mat_stone: int, mat_brass: int,
    root_scale_start: float = 1.65, root_scale_end: float = 1.65, uv_tile: float = 2.4,
):
    """Sweeps a CONTINUOUS Gothic rib that naturally swells thicker (+65% width & depth!) right at the column Tas-de-Charge roots
    and tapers gracefully toward the dome crown -> massive load-bearing masonry with ZERO floating cut-off ends!"""
    n_pts = len(pts)
    arc_s = [0.0]
    for i in range(1, n_pts):
        arc_s.append(arc_s[-1] + (pts[i] - pts[i - 1]).length)
    tot_l = max(1e-5, arc_s[-1])

    rings = []
    for i, p in enumerate(pts):
        t = arc_s[i] / tot_l
        # Smooth cubic root flare near t=0 (start) and/or t=1 (end)
        f_s = max(0.0, 1.0 - t / 0.32) ** 2.0
        f_e = max(0.0, 1.0 - (1.0 - t) / 0.32) ** 2.0
        sc = 1.0 + (root_scale_start - 1.0) * f_s + (root_scale_end - 1.0) * f_e
        hw = width * 0.5 * sc
        dp = depth * sc
        prof = [
            (-hw,        0.05),
            (-hw,       -dp * 0.28),
            (-hw * 0.80, -dp * 0.42),
            (-hw * 0.80, -dp * 0.62),
            (-hw * 0.58, -dp * 0.78),
            (-hw * 0.34, -dp * 0.94),
            (-hw * 0.22, -dp),
            ( hw * 0.22, -dp),
            ( hw * 0.34, -dp * 0.94),
            ( hw * 0.58, -dp * 0.78),
            ( hw * 0.80, -dp * 0.62),
            ( hw * 0.80, -dp * 0.42),
            ( hw,       -dp * 0.28),
            ( hw,        0.05),
        ]
        tang = (pts[1] - pts[0]) if i == 0 else ((pts[-1] - pts[-2]) if i == n_pts - 1 else (pts[i + 1] - pts[i - 1]))
        tang.normalize()
        up = up_hints[i].normalized()
        right = tang.cross(up)
        right = Vector((1.0, 0.0, 0.0)) if right.length < 1e-4 else right.normalized()
        true_up = right.cross(tang).normalized()
        rings.append([bm.verts.new(p + right * rx + true_up * uy) for rx, uy in prof])

    n_p = len(rings[0])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        v0, v1 = arc_s[i] / uv_tile, arc_s[i + 1] / uv_tile
        for j in range(n_p - 1):
            f = bm.faces.new((r0[j], r0[j + 1], r1[j + 1], r1[j]))
            f.material_index = mat_brass if j in (5, 6, 7) else mat_stone
            f.smooth = (j in (4, 5, 6, 7, 8))
            u0, u1 = j / float(n_p - 1), (j + 1) / float(n_p - 1)
            for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_lay].uv = uv


def add_wall_pier_respond_and_belt(bm, uv_lay, wx: float, wy: float, r_shaft_1f: float, r_collar_2f: float,
                                   has_south_arch: bool, has_north_arch: bool,
                                   mat_stone: int, mat_wall: int, mat_brass: int, mat_bronze: int):
    """RED CIRCLE #2 FIX (V3.7 Final): Pure Carved-Stone Gothic Arch-Respond Pilasters + Tapered Corbels + Continuous 2F Belt Collar!
    Zero bright vertical metal stripes; arch springs squarely off carved stone corbels & 2F cornice wraps every pier organically!"""
    for sgn_y, active in ((-1.0, has_south_arch), (+1.0, has_north_arch)):
        if not active:
            continue
        # Main carved stone respond pilaster seamlessly bridging Pier shaft to 1F pointed arch spring (y = wy ± 1.12m)
        y_in = wy + sgn_y * (r_shaft_1f - 0.14)
        y_out = wy + sgn_y * 1.12
        ya, yb = min(y_in, y_out), max(y_in, y_out)
        v35.add_box_uv(bm, uv_lay, wx - 0.25, wx + 0.25, ya, yb, 3.30, 5.40, mat_stone, 3.2, 2.4)
        # Subtle stepped stone pilaster reveal molding (pure carved stone — NO loud white-glare vertical brass bar!)
        y_rev = wy + sgn_y * 1.04
        v35.add_box_uv(bm, uv_lay, wx - 0.29, wx + 0.29, min(y_in, y_rev), max(y_in, y_rev), 3.44, 5.38, mat_stone, 3.2, 2.4)
        # Clean 3-Step Carved-Stone Corbel Bracket tucked snugly directly beneath the exact 1F arch spring (y_out = 1.14m)!
        y_c1 = wy + sgn_y * 1.14
        y_c2 = wy + sgn_y * 1.02
        y_c3 = wy + sgn_y * 0.90
        v35.add_box_uv(bm, uv_lay, wx - 0.31, wx + 0.31, min(y_in, y_c1), max(y_in, y_c1), 3.36, 3.44, mat_bronze, 2.0, 2.0)
        v35.add_box_uv(bm, uv_lay, wx - 0.29, wx + 0.29, min(y_in, y_c1), max(y_in, y_c1), 3.20, 3.36, mat_stone, 3.0, 2.2)
        v35.add_box_uv(bm, uv_lay, wx - 0.24, wx + 0.24, min(y_in, y_c2), max(y_in, y_c2), 3.04, 3.20, mat_stone, 3.0, 2.2)
        v35.add_box_uv(bm, uv_lay, wx - 0.19, wx + 0.19, min(y_in, y_c3), max(y_in, y_c3), 2.92, 3.04, mat_stone, 3.0, 2.2)

    # Continuous Wrap-Around 2F Stone & Brass Entablature Belt Collar embracing Pier A & Pier B (Z=5.36..6.04m)!
    r = r_collar_2f
    add_octagonal_frustum(bm, uv_lay, wx, wy, 5.36, 5.54, r + 0.04, r + 0.08, mat_stone)
    add_octagonal_frustum(bm, uv_lay, wx, wy, 5.54, 5.65, r + 0.11, r + 0.11, mat_brass)
    add_octagonal_frustum(bm, uv_lay, wx, wy, 5.65, 5.84, r + 0.08, r + 0.08, mat_wall)
    add_octagonal_frustum(bm, uv_lay, wx, wy, 5.84, 5.95, r + 0.15, r + 0.17, mat_stone)
    add_octagonal_frustum(bm, uv_lay, wx, wy, 5.95, 6.03, r + 0.18, r + 0.17, mat_brass)


# ==============================================================================
# 3. MAIN V3.7 BUILDER, FBX EXPORT & 5 HIGH-RES CYCLES OPTIX VERIFICATION SHOTS
# ==============================================================================
def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    v35.setup_cycles_render(scene)
    scene.cycles.use_light_tree = False
    scene.render.use_persistent_data = True
    try:
        scene.cycles.denoiser = "OPTIX"
    except Exception:
        pass

    c_floor  = v35.make_collection("01_MAIN_SHELL_FLOOR")
    c_stairs = v35.make_collection("02_MAIN_SHELL_STAIRS")
    c_walls  = v35.make_collection("03_MAIN_SHELL_WALLS_AND_GALLERIES")
    c_domes  = v35.make_collection("04_MAIN_SHELL_TRIPLE_DOMES")
    c_piers  = v35.make_collection("05_MESHY_COLUMNS_26")
    c_rails  = v35.make_collection("06_MESHY_BALUSTRADES_ALL")
    c_astro  = v35.make_collection("07_CENTRAL_ASTROLABE_GODSPACE_REFINED")
    c_lights = v35.make_collection("08_SANCTUM_LIGHTING_4SHADOW")

    # Harmonized V3.7 Materials (Bridged quarry tone between Meshy 4K stone & V3.2 walls + Contact-AO grounded marble!)
    m_floor = v35.build_v32_material("MI_PM_V32_Floor_Marble", "Floor", albedo_tint=0.43, bump_dist_m=0.018,
                                     is_polished_marble=True, clearcoat_weight=0.52, ao_mix=0.35, normal_strength=1.05)
    inject_floor_column_contact_ao(m_floor, [])  # Skill v3.1/v3.2 radial grounding AO around all 26 piers!

    m_plinth_marble = v35.build_v32_material("MI_PM_V37_PlinthMarble", "Floor", albedo_tint=0.36, bump_dist_m=0.014,
                                             is_polished_marble=True, clearcoat_weight=0.42, ao_mix=0.40, normal_strength=1.0)
    m_vault = v35.build_v32_material("MI_PM_V32_Vault_Ashlar", "Vault", albedo_tint=0.43, bump_dist_m=0.026,
                                     is_polished_marble=False, ao_mix=0.45, normal_strength=1.15)
    m_wall  = v35.build_v32_material("MI_PM_V32_Wall_Carved",  "Wall",  albedo_tint=0.41, bump_dist_m=0.030,
                                     is_polished_marble=False, damp_base_z=1.50, ao_mix=0.44, normal_strength=1.20)
    m_stair = v35.build_v32_material("MI_PM_V32_Stair_Marble", "Stair", albedo_tint=0.45, bump_dist_m=0.018,
                                     is_polished_marble=True, clearcoat_weight=0.28, ao_mix=0.36, normal_strength=1.05)
    # Harmonized Carved Trim Stone (matches Meshy column weathered stone hue -> seamless wall/springer/base junctions!)
    m_trim_stone = v35.build_v32_material("MI_PM_TrimStone", "Wall", albedo_tint=0.39, bump_dist_m=0.018,
                                          is_polished_marble=False, damp_base_z=0.45, ao_mix=0.42, normal_strength=1.02)
    m_brass     = v35.build_simple_material("MI_PM_AntiqueBrass", (0.76, 0.56, 0.24, 1.0), metallic=0.95, roughness=0.25)
    m_bronze    = v35.build_simple_material("MI_PM_DarkBronzeGrounding", (0.18, 0.14, 0.09, 1.0), metallic=0.82, roughness=0.52)
    m_rift_glow = v35.build_portal_veil_material("MI_PM_RiftPortalGlow", (0.05, 0.18, 0.44), (0.30, 0.74, 1.0), strength=2.4)
    m_warm_port = v35.build_portal_veil_material("MI_PM_GuildPortalWarm", (0.24, 0.11, 0.04), (0.98, 0.62, 0.20), strength=1.4)
    m_cool_port = v35.build_portal_veil_material("MI_PM_GuildPortalCool", (0.04, 0.20, 0.18), (0.26, 0.86, 0.74), strength=1.4)
    m_oculus    = v35.build_simple_material("MI_PM_StarOculusGlow", (0.95, 0.82, 0.58, 1.0), roughness=0.25, emission=(0.98, 0.82, 0.52, 1.0), em_str=1.5)
    for m_em in (m_rift_glow, m_warm_port, m_cool_port, m_oculus):
        if hasattr(m_em, "cycles"):
            m_em.cycles.emission_sampling = "NONE"

    # ==========================================================================
    # A. 01_MAIN_SHELL_FLOOR (ZERO PALE SQUARE MATS! 26 Sculpted Beveled Octagonal Dark-Marble Plinths!)
    # ==========================================================================
    bm_fl = bmesh.new()
    uv_fl = bm_fl.loops.layers.uv.new("UVMap")
    # Floor material slots: 0=m_floor, 1=m_brass, 2=m_trim_stone, 3=m_plinth_marble

    v35.add_box_uv(bm_fl, uv_fl, -24.0, -6.0,   0.0,  64.0, -0.80, 0.0, 0, 4.0, 4.0, False)
    v35.add_box_uv(bm_fl, uv_fl,   6.0, 24.0,   0.0,  64.0, -0.80, 0.0, 0, 4.0, 4.0, False)
    v35.add_box_uv(bm_fl, uv_fl,  -6.0,  6.0,   0.0,  26.0, -0.80, 0.0, 0, 4.0, 4.0, False)
    v35.add_box_uv(bm_fl, uv_fl,  -6.0,  6.0,  38.0,  64.0, -0.80, 0.0, 0, 4.0, 4.0, False)

    # Smooth 64-segment circular Astrolabe Pit (Ø10.0m, Z=-0.60m)
    N_CIR = 64
    cx_p, cy_p, r_pit = 0.0, 32.0, 5.00
    for k in range(N_CIR):
        a0 = 2.0 * math.pi * k / N_CIR
        a1 = 2.0 * math.pi * (k + 1) / N_CIR
        def sq_pt(ang):
            ca, sa = math.cos(ang), math.sin(ang)
            t = 6.0 / max(abs(ca), abs(sa))
            return Vector((cx_p + ca * t, cy_p + sa * t, 0.0))
        p_o0, p_o1 = sq_pt(a0), sq_pt(a1)
        p_i0 = Vector((cx_p + r_pit * math.cos(a0), cy_p + r_pit * math.sin(a0), 0.0))
        p_i1 = Vector((cx_p + r_pit * math.cos(a1), cy_p + r_pit * math.sin(a1), 0.0))
        f = bm_fl.faces.new([bm_fl.verts.new(p) for p in (p_i0, p_o0, p_o1, p_i1)])
        f.material_index = 0
        for lp in f.loops:
            lp[uv_fl].uv = (lp.vert.co.x / 4.0, lp.vert.co.y / 4.0)
        rings_pit = [(5.00, 0.0), (5.00, -0.20), (4.60, -0.20), (4.60, -0.40), (4.20, -0.40), (4.20, -0.60)]
        for ri in range(len(rings_pit) - 1):
            ra, za = rings_pit[ri]
            rb, zb = rings_pit[ri + 1]
            v0 = bm_fl.verts.new((cx_p + ra * math.cos(a0), cy_p + ra * math.sin(a0), za))
            v1 = bm_fl.verts.new((cx_p + ra * math.cos(a1), cy_p + ra * math.sin(a1), za))
            v2 = bm_fl.verts.new((cx_p + rb * math.cos(a1), cy_p + rb * math.sin(a1), zb))
            v3 = bm_fl.verts.new((cx_p + rb * math.cos(a0), cy_p + rb * math.sin(a0), zb))
            fp = bm_fl.faces.new((v0, v1, v2, v3))
            fp.material_index = 0
            for lp in fp.loops:
                lp[uv_fl].uv = (lp.vert.co.x / 4.0, lp.vert.co.y / 4.0)
        vc_pit = bm_fl.verts.new((cx_p, cy_p, -0.60))
        vf0 = bm_fl.verts.new((cx_p + 4.20 * math.cos(a0), cy_p + 4.20 * math.sin(a0), -0.60))
        vf1 = bm_fl.verts.new((cx_p + 4.20 * math.cos(a1), cy_p + 4.20 * math.sin(a1), -0.60))
        fd = bm_fl.faces.new((vf0, vf1, vc_pit))
        fd.material_index = 0
        for lp in fd.loops:
            lp[uv_fl].uv = (lp.vert.co.x / 4.0, lp.vert.co.y / 4.0)

    # Raised South Entry Terrace (Z=+3.00m) + Clean 14cm Curbs around Pier B & Pier D & Grand Stair Drop-off
    v35.add_box_uv(bm_fl, uv_fl, -24.0, 24.0, 0.0, 2.0, 0.0, 3.00, 0, 4.0, 4.0, True)
    for sgn in (-1.0, 1.0):
        tx_lo, tx_hi = (6.0, 21.0) if sgn > 0 else (-21.0, -6.0)
        v35.add_box_uv(bm_fl, uv_fl, tx_lo, tx_hi, 2.0, 6.96, 0.0, 3.00, 0, 4.0, 4.0, True)
        terrace_holes = [(sgn * 8.0 - 0.76, sgn * 8.0 + 0.76), (sgn * 16.0 - 0.72, sgn * 16.0 + 0.72)]
        for sx0, sx1 in v36.clear_intervals(tx_lo, tx_hi, terrace_holes):
            v35.add_box_uv(bm_fl, uv_fl, sx0, sx1, 6.96, 8.00, 0.0, 3.00, 0, 4.0, 4.0, True)
            v35.add_box_uv(bm_fl, uv_fl, sx0, sx1, 7.84, 8.05, 2.74, 2.86, 1, 2.0, 2.0)
            v35.add_box_uv(bm_fl, uv_fl, sx0 + 0.02, sx1 - 0.02, 7.72, 8.00, 3.00, 3.14, 2, 4.0, 2.4)
        cx0, cx1 = (6.02, 6.34) if sgn > 0 else (-6.34, -6.02)
        v35.add_box_uv(bm_fl, uv_fl, cx0, cx1, 2.00, 7.74, 3.00, 3.14, 2, 4.0, 2.4)
        v35.add_box_uv(bm_fl, uv_fl, cx0 + 0.02, cx1 - 0.02, 2.00, 7.74, 3.14, 3.16, 1, 2.0, 2.0)

    # North Apse Dais (Z=+1.20m)
    v35.add_box_uv(bm_fl, uv_fl, -8.0, 8.0, 56.0, 64.0, 0.0, 1.20, 0, 4.0, 4.0, True)
    v35.add_box_uv(bm_fl, uv_fl, -8.04, 8.04, 55.96, 56.10, 1.14, 1.20, 1, 2.0, 2.0)

    # Palace Brass Floor Inlays + Diamond Medallions + Circular Pit Rim
    for gx in (-4.0, -3.0, 3.0, 4.0):
        v35.add_box_uv(bm_fl, uv_fl, gx - 0.04, gx + 0.04, 8.0, 26.2, 0.0, 0.005, 1, 2.0, 2.0)
        v35.add_box_uv(bm_fl, uv_fl, gx - 0.04, gx + 0.04, 37.8, 53.6, 0.0, 0.005, 1, 2.0, 2.0)
    for gy in (16.0, 24.0, 40.0, 48.0):
        v35.add_box_uv(bm_fl, uv_fl, -4.0, 4.0, gy - 0.035, gy + 0.035, 0.0, 0.005, 1, 2.0, 2.0)
    for gy in (30.0, 34.0):
        v35.add_box_uv(bm_fl, uv_fl, -23.5, -5.8, gy - 0.04, gy + 0.04, 0.0, 0.005, 1, 2.0, 2.0)
        v35.add_box_uv(bm_fl, uv_fl,   5.8, 23.5, gy - 0.04, gy + 0.04, 0.0, 0.005, 1, 2.0, 2.0)
    v35.add_brass_diamond_medallion(bm_fl, uv_fl, 0.0, 16.0, 3.0, 1)
    v35.add_brass_diamond_medallion(bm_fl, uv_fl, 0.0, 48.0, 3.0, 1)
    for r_ring, w_r in [(5.06, 0.14), (5.58, 0.08)]:
        pts = [Vector((cx_p + r_ring * math.cos(2 * math.pi * k / 64.0), cy_p + r_ring * math.sin(2 * math.pi * k / 64.0), 0.008)) for k in range(65)]
        v35.sweep_molded_rib(bm_fl, uv_fl, pts, [Vector((0, 0, 1))] * 65, width=w_r, depth=0.014, mat_stone=1, mat_brass=1)

    # RED CIRCLE #3 FIX: 26 Sculpted 2-Tier Beveled Octagonal Dark-Marble & Dark-Bronze Foundation Plinths (Z=0.00..0.165m)!
    for wx in (-8.0, 8.0):
        for wy, tag, bw, _, _ in v36.MAIN_PIERS_Y:
            add_grounding_octagonal_plinth(bm_fl, uv_fl, wx, wy, 0.0, bw * 0.5, mat_dark_marble=3, mat_stone=2, mat_brass=1, mat_bronze=4, is_2f=False)
    for wx in (-16.0, 16.0):
        for wy in v36.PIER_D_Y:
            add_grounding_octagonal_plinth(bm_fl, uv_fl, wx, wy, 0.0, 0.70, mat_dark_marble=3, mat_stone=2, mat_brass=1, mat_bronze=4, is_2f=False)

    bmesh.ops.recalc_face_normals(bm_fl, faces=bm_fl.faces)
    me_fl = bpy.data.meshes.new("SM_PM_Floor_Main_Mesh")
    bm_fl.to_mesh(me_fl)
    bm_fl.free()
    for m in (m_floor, m_brass, m_trim_stone, m_plinth_marble, m_bronze):
        me_fl.materials.append(m)
    obj_fl = v35.link_obj(bpy.data.objects.new("SM_PM_Floor_Main", me_fl), c_floor)

    # ==========================================================================
    # B. 02_MAIN_SHELL_STAIRS (V3.6 Unobstructed Grand Staircase & 2F Stairs)
    # ==========================================================================
    bm_st, bm_ucx = bmesh.new(), bmesh.new()
    uv_st = bm_st.loops.layers.uv.new("UVMap")
    v35.add_stair_flight(bm_st, uv_st, bm_ucx, -5.56, 5.56, 2.0, +1.0, 3.00, -0.20, 0.40, 15, 0, 1)
    for sx0, sx1 in [(-6.00, -5.56), (5.56, 6.00)]:
        v36.add_sloped_stringer(bm_st, uv_st, sx0, sx1, 2.00, 8.00, 0.0, 3.16, 0.16, 2, 1)
        v35.add_box_uv(bm_st, uv_st, sx0 - 0.02, sx1 + 0.02, 8.00, 8.20, 0.0, 0.16, 2, 4.0, 2.4)
    v35.add_stair_flight(bm_st, uv_st, bm_ucx, -23.98, -21.02, 2.00, +1.0, 3.00, +0.20, 0.392, 15, 0, 1)
    v35.add_stair_flight(bm_st, uv_st, bm_ucx,  21.02,  23.98, 2.00, +1.0, 3.00, +0.20, 0.392, 15, 0, 1)
    for x_out, x_mid, x_in in [(-23.98, -22.0, -20.02), (20.02, 22.0, 23.98)]:
        v35.add_stair_flight(bm_st, uv_st, bm_ucx, min(x_in, x_mid), max(x_in, x_mid), 56.16, +1.0, 0.00, +0.20, 0.350, 15, 0, 1)
        v35.add_box_uv(bm_st, uv_st, min(x_out, x_in), max(x_out, x_in), 61.42, 63.40, 0.0, 3.00, 0, 4.0, 4.0, True)
        v35.add_stair_flight(bm_st, uv_st, bm_ucx, min(x_out, x_mid), max(x_out, x_mid), 61.42, -1.0, 3.00, +0.20, 0.350, 15, 0, 1)
    v35.add_stair_flight(bm_st, uv_st, bm_ucx, -6.0, 6.0, 53.6, +1.0, 0.00, +0.20, 0.40, 6, 0, 1)

    bmesh.ops.recalc_face_normals(bm_st, faces=bm_st.faces)
    me_st = bpy.data.meshes.new("SM_PM_Stairs_All_Mesh")
    bm_st.to_mesh(me_st)
    bm_st.free()
    for m in (m_stair, m_brass, m_trim_stone):
        me_st.materials.append(m)
    obj_st = v35.link_obj(bpy.data.objects.new("SM_PM_Stairs_All", me_st), c_stairs)

    bmesh.ops.recalc_face_normals(bm_ucx, faces=bm_ucx.faces)
    me_ucx = bpy.data.meshes.new("UCX_SM_PM_Stairs_All_Mesh")
    bm_ucx.to_mesh(me_ucx)
    bm_ucx.free()
    obj_ucx = v35.link_obj(bpy.data.objects.new("UCX_SM_PM_Stairs_All", me_ucx), c_stairs)
    obj_ucx.hide_render = True
    obj_ucx.display_type = "WIRE"

    # ==========================================================================
    # C. 03_MAIN_SHELL_WALLS_AND_GALLERIES (RED CIRCLES #1, #2, #3 ALL BUILT IN!)
    # ==========================================================================
    bm_wl = bmesh.new()
    uv_wl = bm_wl.loops.layers.uv.new("UVMap")
    # Slots: 0=m_wall, 1=m_trim_stone, 2=m_brass, 3=m_warm_port, 4=m_cool_port, 5=m_rift_glow, 6=m_floor, 7=m_plinth_marble

    # 1) Outer West & East Walls (Z=0..13.2m) + Engaged Pilasters w/ Impost Capitals at Z=9.60m!
    for wall_x, thick, side_mat_port in [(-24.0, -1.0, 3), (24.0, +1.0, 4)]:
        sgn = 1.0 if thick > 0 else -1.0
        for bay in range(8):
            y0, y1 = bay * 8.0, (bay + 1) * 8.0
            ym = 0.5 * (y0 + y1)
            if 1 <= bay <= 6:
                v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", wall_x, thick, y0, y1, 0.0, 6.00,
                                              open_w=4.00, open_z0=0.0, open_z_spring=3.00, open_z_crown=4.80,
                                              mat_wall=0, mat_trim=1, mat_brass=2, n_seg=32, multi_order=True)
                px_gl = wall_x + thick * 0.72
                v35.add_pointed_arch_fill_panel(bm_wl, uv_wl, "X", px_gl, ym, 3.94, 0.02, 3.00, 4.78, side_mat_port, n_seg=28)
                px_bk = wall_x + thick * 1.45
                v35.add_box_uv(bm_wl, uv_wl, min(wall_x + thick, px_bk), max(wall_x + thick, px_bk), y0 + 1.5, y1 - 1.5, 0.0, 5.2, 0, 4.0, 2.4)
                for ya, yb in [(y0 + 0.45, ym - 2.24), (ym + 2.24, y1 - 0.45)]:
                    xd0, xd1 = wall_x, wall_x - sgn * 0.14
                    v35.add_box_uv(bm_wl, uv_wl, min(xd0, xd1), max(xd0, xd1), ya, yb, 0.0, 1.04, 1, 4.0, 2.4)
                    v35.add_box_uv(bm_wl, uv_wl, min(xd0, xd1 - sgn * 0.04), max(xd0, xd1 - sgn * 0.04), ya, yb, 1.04, 1.12, 2, 2.0, 2.0)
            else:
                v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", wall_x, thick, y0, y1, 0.0, 6.00, 0.0, 0, 0, 0, 0, 1, 2)
            v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", wall_x, thick * 0.52, y0, y1, 6.00, 13.00,
                                          open_w=3.80, open_z0=6.60, open_z_spring=9.10, open_z_crown=11.10,
                                          mat_wall=0, mat_trim=1, mat_brass=2, n_seg=28, multi_order=True)
            wb0, wb1 = wall_x + thick * 0.52, wall_x + thick
            v35.add_box_uv(bm_wl, uv_wl, min(wb0, wb1), max(wb0, wb1), y0, y1, 6.00, 13.20, 0, 4.0, 2.4)

        for wy in (8.0, 16.0, 24.0, 32.0, 40.0, 48.0, 56.0):
            hw = 0.72 if wy in (24.0, 40.0) else 0.52
            xb0, xb1 = wall_x + thick, wall_x + thick * 2.0
            v35.add_box_uv(bm_wl, uv_wl, min(xb0, xb1), max(xb0, xb1), wy - hw, wy + hw, 0.0, 13.20, 0, 4.0, 2.4)
            z_pil_bot = 6.00 if wy in (8.0, 56.0) else 0.0
            xi0, xi1 = wall_x, wall_x - sgn * 0.42
            v35.add_box_uv(bm_wl, uv_wl, min(xi0, xi1), max(xi0, xi1), wy - hw * 0.68, wy + hw * 0.68, z_pil_bot, 9.76, 1, 4.0, 2.4)
            for zc in (1.04, 3.24, 5.96, 9.62):
                if zc >= z_pil_bot - 0.05:
                    v35.add_box_uv(bm_wl, uv_wl, min(xi0, xi1 - sgn * 0.08), max(xi0, xi1 - sgn * 0.08), wy - hw * 0.78, wy + hw * 0.78, zc, zc + 0.12, 2, 2.0, 2.0)

    # 2) South Entrance Wall + Vestibule & North Apse Rift Seal Wall
    v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", 0.0, -1.0, -25.0, -8.0, 0.0, 14.00, 0.0, 0, 0, 0, 0, 1, 2)
    v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", 0.0, -1.0,   8.0, 25.0, 0.0, 14.00, 0.0, 0, 0, 0, 0, 1, 2)
    v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", 0.0, -1.0,  -8.0,  8.0, 0.0, 19.80,
                                  open_w=6.00, open_z0=3.00, open_z_spring=6.60, open_z_crown=9.00,
                                  mat_wall=0, mat_trim=1, mat_brass=2, n_seg=36, multi_order=True)
    v35.add_box_uv(bm_wl, uv_wl, -4.2,  4.2, -4.5,  0.0, 2.60, 3.00, 6, 4.0, 4.0, True)
    v35.add_box_uv(bm_wl, uv_wl, -4.2,  4.2, -4.5,  0.0, 9.20, 9.60, 0, 4.0, 2.4)
    v35.add_box_uv(bm_wl, uv_wl, -4.5, -3.4, -4.5, -1.0, 3.00, 9.20, 0, 4.0, 2.4)
    v35.add_box_uv(bm_wl, uv_wl,  3.4,  4.5, -4.5, -1.0, 3.00, 9.20, 0, 4.0, 2.4)
    v35.add_box_uv(bm_wl, uv_wl, -4.5,  4.5, -4.6, -4.2, 2.80, 9.60, 0, 4.0, 2.4)

    v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", 64.0, +1.0, -25.0, -8.0, 0.0, 14.00, 0.0, 0, 0, 0, 0, 1, 2)
    v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", 64.0, +1.0,   8.0, 25.0, 0.0, 14.00, 0.0, 0, 0, 0, 0, 1, 2)
    v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", 64.0, +1.0,  -8.0,  8.0, 0.0, 19.80,
                                  open_w=10.00, open_z0=1.20, open_z_spring=7.20, open_z_crown=13.20,
                                  mat_wall=0, mat_trim=1, mat_brass=2, n_seg=44, multi_order=True)
    v35.add_box_uv(bm_wl, uv_wl, -5.8, 5.8, 65.0, 66.2, 1.0, 14.0, 0, 4.0, 2.4)
    v35.add_pointed_arch_fill_panel(bm_wl, uv_wl, "Y", 64.78, 0.0, 9.90, 1.20, 7.20, 13.14, 5, n_seg=40, split_gap=0.0)
    v35.add_pointed_arch_fill_panel(bm_wl, uv_wl, "Y", 64.44, 0.0, 9.86, 1.20, 7.20, 13.10, 1, n_seg=40, split_gap=0.72)
    v35.add_box_uv(bm_wl, uv_wl, -0.44, -0.34, 64.36, 64.46, 1.20, 12.65, 2, 2.0, 2.0)
    v35.add_box_uv(bm_wl, uv_wl,  0.34,  0.44, 64.36, 64.46, 1.20, 12.65, 2, 2.0, 2.0)

    # 3) Longitudinal 1F Arcade Spandrels + Upper Clerestory Walls (raised spring to Z=9.76m to meet new Impost/Tas-de-Charge!)
    Z_VAULT_SP = 9.76
    for sx in (-8.0, 8.0):
        wx_start = sx - 0.13
        tx = 0.26
        for bay in range(8):
            y0, y1 = bay * 8.0, (bay + 1) * 8.0
            if bay in (1, 2, 5, 6, 7):
                # 1F Arcade Spandrel strictly Z=3.30..5.40m (open_w = 5.76m -> lands squarely on our new Sculpted Arch-Respond Pilasters!)
                v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", wx_start, tx, y0, y1, 3.30, 5.40,
                                              open_w=5.76, open_z0=3.30, open_z_spring=3.44, open_z_crown=5.14,
                                              mat_wall=0, mat_trim=1, mat_brass=2, n_seg=32, multi_order=True)
            if bay not in (3, 4):
                v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", wx_start, tx, y0, y1, Z_VAULT_SP, 20.00,
                                              open_w=8.00, open_z0=Z_VAULT_SP, open_z_spring=Z_VAULT_SP, open_z_crown=Z_VAULT_SP + 3.60,
                                              mat_wall=0, mat_trim=1, mat_brass=2, n_seg=24, multi_order=False)
        v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", wx_start, tx, 24.0, 40.0, Z_VAULT_SP, 24.00,
                                      open_w=16.00, open_z0=Z_VAULT_SP, open_z_spring=Z_VAULT_SP, open_z_crown=Z_VAULT_SP + 4.20,
                                      mat_wall=0, mat_trim=1, mat_brass=2, n_seg=36, multi_order=False)

    for sx in (-16.0, 16.0):
        for bay in range(8):
            y0, y1 = bay * 8.0, (bay + 1) * 8.0
            v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", sx - 0.12, 0.24, y0, y1, Z_VAULT_SP, Z_VAULT_SP + 3.95,
                                          open_w=8.00, open_z0=Z_VAULT_SP, open_z_spring=Z_VAULT_SP, open_z_crown=Z_VAULT_SP + 3.00,
                                          mat_wall=0, mat_trim=1, mat_brass=2, n_seg=24, multi_order=False)

    for wy in (24.0, 40.0):
        v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", wy - 0.28, +0.56, -8.3, 8.3, 18.16, 24.00,
                                      open_w=16.0, open_z0=Z_VAULT_SP, open_z_spring=Z_VAULT_SP, open_z_crown=18.16,
                                      mat_wall=0, mat_trim=1, mat_brass=2, n_seg=36, multi_order=False)

    # 4) RED CIRCLE #2 FIX: Sculpted Engaged Arch-Respond Pilasters + Impost Corbels + 2F Wrap-Around Entablature Collars!
    # Map which piers receive 1F arches on South (-Y) and North (+Y) sides (bays 1, 2, 5, 6, 7 have 1F arches!)
    pier_arch_flags = {
        8.0:  (False, True),   # Pier B: bay 0 open, bay 1 arched!
        16.0: (True,  True),   # Pier C: bays 1 & 2 arched!
        24.0: (True,  False),  # Pier A: bay 2 arched, bay 3 transept open!
        40.0: (False, True),   # Pier A: bay 4 transept open, bay 5 arched!
        48.0: (True,  True),   # Pier C: bays 5 & 6 arched!
        56.0: (True,  True),   # Pier B: bays 6 & 7 arched!
    }
    for sx in (-8.0, 8.0):
        for wy, tag, bw, r2f, _ in v36.MAIN_PIERS_Y:
            has_s, has_n = pier_arch_flags[wy]
            r_1f_shaft = 0.80 if tag == "PierA" else (0.67 if tag == "PierB" else 0.37)
            if tag in ("PierA", "PierB"):
                add_wall_pier_respond_and_belt(bm_wl, uv_wl, sx, wy, r_1f_shaft, r2f, has_s, has_n, mat_stone=1, mat_wall=0, mat_brass=2, mat_bronze=8)
            else:
                for sgn_y, active in ((-1.0, has_s), (+1.0, has_n)):
                    if not active:
                        continue
                    y_in = wy + sgn_y * 0.30
                    y_out = wy + sgn_y * 1.12
                    v35.add_box_uv(bm_wl, uv_wl, sx - 0.22, sx + 0.22, min(y_in, y_out), max(y_in, y_out), 3.30, 5.40, 1, 3.2, 2.4)
                    y_c1 = wy + sgn_y * 1.14
                    v35.add_box_uv(bm_wl, uv_wl, sx - 0.28, sx + 0.28, min(y_in, y_c1), max(y_in, y_c1), 3.36, 3.44, 8, 2.0, 2.0)
                    v35.add_box_uv(bm_wl, uv_wl, sx - 0.26, sx + 0.26, min(y_in, y_c1), max(y_in, y_c1), 3.16, 3.36, 1, 3.0, 2.2)

    # 5) 2F Mezzanine Decks + Entablature + Balustrade Curbs + OCTAGONAL 2F Grounding Collars (ZERO square mats!)
    holes_main_y = [(wy - r2f, wy + r2f) for wy, _, _, r2f, _ in v36.MAIN_PIERS_Y]
    holes_pierd_y = [(wy - v36.PIER_D_R, wy + v36.PIER_D_R) for wy in v36.PIER_D_Y]
    main_clear_spans = v36.clear_intervals(0.0, 64.0, holes_main_y)
    pierd_clear_spans = v36.clear_intervals(0.0, 64.0, holes_pierd_y)

    for side in (-1.0, 1.0):
        def add_side_slab(ax0, ax1, ay0, ay1):
            x0, x1 = (ax0, ax1) if side > 0 else (-ax1, -ax0)
            v35.add_box_uv(bm_wl, uv_wl, x0, x1, ay0, ay1, 5.40, 6.00, 6, 4.0, 4.0, True)

        for sy0, sy1 in main_clear_spans:
            add_side_slab(8.00, 9.20, sy0, sy1)
        add_side_slab(9.20, 15.26, 0.0, 64.0)
        for sy0, sy1 in pierd_clear_spans:
            add_side_slab(15.26, 16.74, sy0, sy1)
        add_side_slab(16.74, 21.00,  0.0,  8.0)
        add_side_slab(16.74, 24.00,  8.0, 56.0)
        add_side_slab(16.74, 20.00, 56.0, 64.0)

        xe = 8.0 if side > 0 else -8.0
        sgn_in = -1.0 if side > 0 else 1.0
        xc_lo = xe + (0.04 if side > 0 else -0.30)
        xc_hi = xe + (0.30 if side > 0 else -0.04)

        for sy0, sy1 in main_clear_spans:
            v35.add_box_uv(bm_wl, uv_wl, xe - 0.16, xe + 0.16, sy0, sy1, 5.38, 5.56, 1, 4.0, 2.4)
            v35.add_box_uv(bm_wl, uv_wl, xe - 0.22, xe + 0.22, sy0, sy1, 5.56, 5.66, 2, 2.0, 2.0)
            v35.add_box_uv(bm_wl, uv_wl, xe - 0.18, xe + 0.18, sy0, sy1, 5.66, 5.84, 0, 4.0, 2.4)
            v35.add_box_uv(bm_wl, uv_wl, xe - 0.28, xe + 0.28, sy0, sy1, 5.84, 5.94, 1, 4.0, 2.4)
            v35.add_box_uv(bm_wl, uv_wl, xe - 0.30, xe + 0.30, sy0, sy1, 5.94, 6.01, 2, 2.0, 2.0)
            yd = math.ceil((sy0 + 0.25) / 0.80) * 0.80
            while yd <= sy1 - 0.25:
                v35.add_box_uv(bm_wl, uv_wl, xe + sgn_in * 0.14, xe + sgn_in * 0.28, yd - 0.12, yd + 0.12, 5.74, 5.85, 1, 2.0, 2.0)
                yd += 0.80
            v35.add_box_uv(bm_wl, uv_wl, xc_lo, xc_hi, sy0 + 0.02, sy1 - 0.02, 6.00, 6.14, 1, 4.0, 2.4)
            v35.add_box_uv(bm_wl, uv_wl, xc_lo + 0.02, xc_hi - 0.02, sy0 + 0.02, sy1 - 0.02, 6.14, 6.165, 2, 2.0, 2.0)

        # Watertight dark-marble floor infill + Sculpted Octagonal 2F Plinth Collars around all Pier A/B/C/D shafts!
        for wy, tag, _, r2f, _ in v36.MAIN_PIERS_Y:
            wx = 8.0 * side
            if side > 0:
                v35.add_box_uv(bm_wl, uv_wl, 8.0, 9.20, wy - r2f, wy + r2f, 5.94, 6.00, 6, 4.0, 4.0, True)
            else:
                v35.add_box_uv(bm_wl, uv_wl, -9.20, -8.0, wy - r2f, wy + r2f, 5.94, 6.00, 6, 4.0, 4.0, True)
            r_sh_2f = 0.80 if tag == "PierA" else (0.67 if tag == "PierB" else 0.37)
            add_grounding_octagonal_plinth(bm_wl, uv_wl, wx, wy, 6.00, r_sh_2f, mat_dark_marble=7, mat_stone=1, mat_brass=2, mat_bronze=8, is_2f=True)

        for wy in v36.PIER_D_Y:
            wx = 16.0 * side
            r = v36.PIER_D_R
            # Solid dark marble floor surface right up to Pier D's octagonal collar (ZERO pale square mat, ZERO dark cracks!)
            v35.add_box_uv(bm_wl, uv_wl, wx - r, wx + r, wy - r, wy + r, 5.94, 6.00, 6, 4.0, 4.0, True)
            add_grounding_octagonal_plinth(bm_wl, uv_wl, wx, wy, 6.00, 0.38, mat_dark_marble=7, mat_stone=1, mat_brass=2, mat_bronze=8, is_2f=True)

        for ax, y0, y1 in [(20.86, 0.2, 7.8), (19.86, 56.2, 63.8)]:
            cx = ax * side
            v35.add_box_uv(bm_wl, uv_wl, cx - 0.14, cx + 0.14, y0, y1, 6.00, 6.14, 1, 4.0, 2.4)
            v35.add_box_uv(bm_wl, uv_wl, cx - 0.12, cx + 0.12, y0, y1, 6.14, 6.165, 2, 2.0, 2.0)

    # 6) IMAGE-1 FIX: Add Sculpted 16m Coffered Stone & Brass 1F Transept Transition Ceilings (X=±8..±16, Y=24..40)
    # Eliminates the 2 unsupported hanging 1F vault corners at (X=±8, Y=32) completely!
    for side in (-1.0, 1.0):
        add_1f_transept_coffered_transition(bm_wl, uv_wl, side, mat_wall=0, mat_stone=1, mat_brass=2, mat_bronze=8)

    # 7) RED CIRCLE #1 + IMAGE-2 FIX: VAULT-CONFORMAL GOTHIC IMPOST + MOLDED CROWN-CAPPED TAS-DE-CHARGE OVER ALL 26 COLUMNS!
    for wx in (-8.0, 8.0):
        for wy, tag, _, _, r_ab in v36.MAIN_PIERS_Y:
            add_tas_de_charge_springer(bm_wl, uv_wl, wx, wy, z_abacus=9.58, r_abacus=r_ab, mat_stone=1, mat_brass=2, mat_bronze=8, is_main_nave=True)
    for wx in (-16.0, 16.0):
        for wy in v36.PIER_D_Y:
            add_tas_de_charge_springer(bm_wl, uv_wl, wx, wy, z_abacus=9.58, r_abacus=0.76, mat_stone=1, mat_brass=2, mat_bronze=8, is_main_nave=False)

    bmesh.ops.recalc_face_normals(bm_wl, faces=bm_wl.faces)
    me_wl = bpy.data.meshes.new("SM_PM_Walls_And_Galleries_Mesh")
    bm_wl.to_mesh(me_wl)
    bm_wl.free()
    for m in (m_wall, m_trim_stone, m_brass, m_warm_port, m_cool_port, m_rift_glow, m_floor, m_plinth_marble, m_bronze):
        me_wl.materials.append(m)
    obj_wl = v35.link_obj(bpy.data.objects.new("SM_PM_Walls_And_Galleries", me_wl), c_walls)

    # ==========================================================================
    # D. 04_MAIN_SHELL_TRIPLE_DOMES (Continuous Root-Tapered Heavy Ribs flaring organically into Tas-de-Charge!)
    # ==========================================================================
    # Monkey-patch v35.sweep_molded_rib temporarily to use our continuous root-flared Gothic rib sweeper on ALL domes & vaults!
    orig_sweep = v35.sweep_molded_rib
    def _flared_rib(bm, uv_lay, pts, up_hints, width, depth, mat_stone, mat_brass, uv_tile=2.4):
        # Flare both ends of arches/groin ribs (+65% thickness at column springer roots!), keep lantern rings uniform
        is_closed_loop = (pts[0] - pts[-1]).length < 0.05
        if is_closed_loop or width < 0.16:
            return orig_sweep(bm, uv_lay, pts, up_hints, width, depth, mat_stone, mat_brass, uv_tile)
        # Dome diagonal ribs go from corner (pts[0], low Z) to oculus (pts[-1], high Z): flare ONLY low-Z root end(s)!
        s_start = 1.68 if pts[0].z < 11.2 else 1.0
        s_end   = 1.68 if pts[-1].z < 11.2 else 1.0
        return sweep_tapered_molded_rib(bm, uv_lay, pts, up_hints, width, depth, mat_stone, mat_brass, s_start, s_end, uv_tile)

    v35.sweep_molded_rib = _flared_rib
    dome_mats = [m_vault, m_trim_stone, m_brass, m_oculus]
    me_dome_std    = v35.build_dome_16x16_mesh("SM_PM_Dome_Std16x16",  h_crown=9.60,  is_star_lantern=False, mats=dome_mats)
    me_dome_star   = v35.build_dome_16x16_mesh("SM_PM_Dome_Star16x16", h_crown=13.20, is_star_lantern=True,  mats=dome_mats)
    me_vault_end   = v35.build_groin_vault_mesh("SM_PM_Vault_End16x8", 16.0, 8.0, Z_VAULT_SP, 8.40, 0.44, 0.56, dome_mats, lift=0.14, add_roof_cap=True, inset_x=0.28, inset_y=0.36)
    me_side_1f     = v35.build_groin_vault_mesh("SM_PM_Vault_Side1F_8x8",   8.0, 8.0, 3.30, 1.92, 0.24, 0.28, dome_mats, lift=0.04, add_roof_cap=False, inset_x=0.24, inset_y=0.16)
    me_side_2f_i   = v35.build_groin_vault_mesh("SM_PM_Vault_Side2FIn_8x8", 8.0, 8.0, Z_VAULT_SP, 3.60, 0.30, 0.40, dome_mats, lift=0.14, add_roof_cap=True, inset_x=0.28, inset_y=0.18)
    me_side_2f_o   = v35.build_groin_vault_mesh("SM_PM_Vault_Side2FOut_8x8", 8.0, 8.0, Z_VAULT_SP, 3.00, 0.28, 0.38, dome_mats, lift=0.14, add_roof_cap=True, inset_x=0.26, inset_y=0.18)
    me_transept_2f = v35.build_groin_vault_mesh("SM_PM_Vault_Transept2F_8x16", 8.0, 16.0, Z_VAULT_SP, 4.20, 0.34, 0.44, dome_mats, lift=0.18, add_roof_cap=True, inset_x=0.28, inset_y=0.24)
    v35.sweep_molded_rib = orig_sweep

    for name, mesh, cy, z_off in [
        ("Vault_End_South",    me_vault_end,  4.0, 0.00),
        ("Dome_01_Welcome",    me_dome_std,  16.0, 0.16),
        ("Dome_02_StarCenter", me_dome_star, 32.0, 0.16),
        ("Dome_03_HighGuild",  me_dome_std,  48.0, 0.16),
        ("Vault_End_North",    me_vault_end, 60.0, 0.00),
    ]:
        o = v35.link_obj(bpy.data.objects.new(name, mesh), c_domes)
        o.location = Vector((0.0, cy, z_off))

    for cx, tag in [(-12.0, "WI"), (12.0, "EI")]:
        ot = v35.link_obj(bpy.data.objects.new(f"Vault2F_{tag}_Transept8x16", me_transept_2f), c_domes)
        ot.location = Vector((cx, 32.0, 0.0))

    for bay in range(8):
        cy = bay * 8.0 + 4.0
        for cx, me_2f, tag in [(-20.0, me_side_2f_o, "WO"), (-12.0, me_side_2f_i, "WI"), (12.0, me_side_2f_i, "EI"), (20.0, me_side_2f_o, "EO")]:
            # Skip Bay 0 (Entry Terrace), Bay 7 Outer (Rear Stairwell), AND Bays 3+4 Inner 1F (now our 16m Coffered Transition Hall -> ZERO hanging (X=±8,Y=32) corner!)
            skip_1f = (bay == 0) or (bay == 7 and abs(cx) > 16.0) or (bay in (3, 4) and abs(cx) < 16.0)
            if not skip_1f:
                o1 = v35.link_obj(bpy.data.objects.new(f"Vault1F_{tag}_B{bay}", me_side_1f), c_domes)
                o1.location = Vector((cx, cy, 0.0))
            if not (bay in (3, 4) and abs(cx) < 16.0):
                o2 = v35.link_obj(bpy.data.objects.new(f"Vault2F_{tag}_B{bay}", me_2f), c_domes)
                o2.location = Vector((cx, cy, 0.0))

    # ==========================================================================
    # E. APPEND REFINED MESHY KIT + APPLY SKILL v3.1/v3.2 CAPILLARY GROUNDING + ASSEMBLE!
    # ==========================================================================
    kit_names = [
        "SM_PM_Pier_Clustered_A", "SM_PM_Pier_Clustered_B", "SM_PM_Pier_Octagonal_CD",
        "SM_PM_Balustrade_Unit_2m", "SM_PM_Balustrade_Tile_167m", "SM_PM_Balustrade_EndPost",
        "SM_PM_Balustrade_StairSlope_6m", "SM_PM_Balustrade_PitArc_58deg",
    ]
    with bpy.data.libraries.load(str(KIT_BLEND), link=False) as (df, dt):
        dt.meshes = [m for m in df.meshes if any(m.startswith(k) for k in kit_names)]

    def get_kit_mesh(prefix: str) -> bpy.types.Mesh:
        for m in bpy.data.meshes:
            if m.name.startswith(prefix):
                return m
        raise RuntimeError(f"Missing kit mesh {prefix}")

    me_pier_a  = get_kit_mesh("SM_PM_Pier_Clustered_A")
    me_pier_b  = get_kit_mesh("SM_PM_Pier_Clustered_B")
    me_col_cd  = get_kit_mesh("SM_PM_Pier_Octagonal_CD")
    me_r_tile  = get_kit_mesh("SM_PM_Balustrade_Tile_167m")
    me_r_post  = get_kit_mesh("SM_PM_Balustrade_EndPost")
    me_r_stair = get_kit_mesh("SM_PM_Balustrade_StairSlope_6m")
    me_r_arc   = get_kit_mesh("SM_PM_Balustrade_PitArc_58deg")

    # Apply Skill v3.1/v3.2 bottom capillary dampness & contact-AO grounding to column materials!
    for m_col in (me_pier_a.materials[0], me_col_cd.materials[0]):
        inject_capillary_grounding_on_meshy_mat(m_col, base_z0=0.14, height_m=0.52, darken=0.70)

    # Place ALL 26 Meshy Hero Columns seated solidly sunk -2cm at Z=+0.14m inside the 2-tier Octagonal Plinth (top Z=+9.58m!)
    for wx in (-8.0, 8.0):
        for wy, tag, _, _, _ in v36.MAIN_PIERS_Y:
            me = me_pier_a if tag == "PierA" else (me_pier_b if tag == "PierB" else me_col_cd)
            o = bpy.data.objects.new(f"Inst_{tag}_X{int(wx)}_Y{int(wy)}", me)
            o.location = Vector((wx, wy, 0.14))
            c_piers.objects.link(o)
    for wx in (-16.0, 16.0):
        for wy in v36.PIER_D_Y:
            o = bpy.data.objects.new(f"Inst_PierD_X{int(wx)}_Y{int(wy)}", me_col_cd)
            o.location = Vector((wx, wy, 0.14))
            c_piers.objects.link(o)

    # Place ALL Meshy Balustrades cleanly across 2F, stairwells, terrace, Grand Staircase & Pit!
    for side in (-1.0, 1.0):
        stag = "E" if side > 0 else "W"
        rx = 8.17 * side
        for idx, (sy0, sy1) in enumerate(main_clear_spans):
            v36.place_instanced_balustrade_run(c_rails, f"Rail_2FNave_{stag}_S{idx}",
                                               Vector((rx, sy0 + 0.03, 0.0)), Vector((rx, sy1 - 0.03, 0.0)), 6.16,
                                               me_r_tile, me_r_post, add_end_post=True)
        v36.place_instanced_balustrade_run(c_rails, f"Rail_2FStairFront_{stag}",
                                           Vector((20.86 * side, 0.22, 0.0)), Vector((20.86 * side, 7.78, 0.0)), 6.16,
                                           me_r_tile, me_r_post, add_end_post=True)
        v36.place_instanced_balustrade_run(c_rails, f"Rail_2FStairRear_{stag}",
                                           Vector((19.86 * side, 56.22, 0.0)), Vector((19.86 * side, 63.78, 0.0)), 6.16,
                                           me_r_tile, me_r_post, add_end_post=True)
        p_b_out, p_d_in, p_d_out, p_st_in = 8.76 * side, 15.28 * side, 16.72 * side, 20.92 * side
        v36.place_instanced_balustrade_run(c_rails, f"Rail_TerraceMid_{stag}",
                                           Vector((min(p_b_out, p_d_in), 7.86, 0.0)), Vector((max(p_b_out, p_d_in), 7.86, 0.0)), 3.135,
                                           me_r_tile, me_r_post, add_end_post=True)
        v36.place_instanced_balustrade_run(c_rails, f"Rail_TerraceOut_{stag}",
                                           Vector((min(p_d_out, p_st_in), 7.86, 0.0)), Vector((max(p_d_out, p_st_in), 7.86, 0.0)), 3.135,
                                           me_r_tile, me_r_post, add_end_post=True)
        v36.place_instanced_balustrade_run(c_rails, f"Rail_TerraceSideDrop_{stag}",
                                           Vector((6.18 * side, 2.02, 0.0)), Vector((6.18 * side, 7.84, 0.0)), 3.155,
                                           me_r_tile, me_r_post, add_end_post=True)
        o_st = bpy.data.objects.new(f"Rail_GrandStairSlope_{stag}", me_r_stair)
        o_st.location = Vector((5.78 * side, 2.00, 3.15))
        o_st.rotation_euler = Euler((0.0, 0.0, math.radians(90.0)), "XYZ")
        c_rails.objects.link(o_st)

    for idx, deg in enumerate((45.0, 135.0, 225.0, 315.0)):
        oa = bpy.data.objects.new(f"Rail_AstrolabePitArc_{idx}", me_r_arc)
        oa.location = Vector((0.0, 32.0, 0.01))
        oa.rotation_euler = Euler((0.0, 0.0, math.radians(deg)), "XYZ")
        c_rails.objects.link(oa)

    # ==========================================================================
    # F. INSTALL REFINED GODSPACE COSMIC ASTROLABE AT (0, 32.0, Z=+4.45m)!
    # ==========================================================================
    m_star = astro.build_refined_starfield_material()
    m_gold = astro.build_engraved_gold_material()
    m_sapp = astro.build_sapphire_material()

    with bpy.data.libraries.load(str(astro.GODSPACE_BLEND), link=False) as (df, dt):
        dt.objects = [n for n in df.objects if n not in ("Cool edge", "Warm key", "Low-angle game-distance camera")]

    orig_gs_center = Vector((0.0, 28.6, 5.0))
    orb_center = Vector((0.0, 32.0, 4.45))
    parent_empty = bpy.data.objects.new("ROOT_CentralAstrolabe_GodSpace", None)
    parent_empty.location = orb_center
    parent_empty.rotation_euler = Euler((0.0, 0.0, math.radians(22.0)), "XYZ")
    parent_empty.scale = Vector((1.28, 1.28, 1.28))
    c_astro.objects.link(parent_empty)

    gs_meshes = []
    for obj in dt.objects:
        if obj is None or obj.type != "MESH":
            continue
        c_astro.objects.link(obj)
        gs_meshes.append(obj)
    bpy.context.view_layer.update()
    for obj in gs_meshes:
        shift = Matrix.Translation(-orig_gs_center) @ obj.matrix_world.copy()
        obj.data.transform(shift)
        obj.matrix_world = Matrix.Identity(4)
        obj.location = Vector((0.0, 0.0, 0.0))
        obj.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        obj.scale = Vector((1.0, 1.0, 1.0))
        obj.parent = parent_empty
        for i, slot in enumerate(obj.data.materials):
            if slot is None:
                continue
            nm = slot.name.lower()
            if "starfield" in nm:
                obj.data.materials[i] = m_star
            elif "gold" in nm:
                obj.data.materials[i] = m_gold
            elif "sapphire" in nm:
                obj.data.materials[i] = m_sapp

    cradle_obj = astro.build_astrolabe_cradle_and_rings(orb_center, pit_z=-0.60, m_marble=m_floor, m_gold=m_gold, m_sapphire=m_sapp)
    c_astro.objects.link(cradle_obj)

    # ==========================================================================
    # G. LIGHTING (4 Shadow Cathedral Keys + Non-Shadow Sconces)
    # ==========================================================================
    v35.add_point_light(c_lights, "Light_Shadow_01_Dome1",     (0.0, 16.0, 13.8),  8400, (1.0, 0.74, 0.40), radius=1.3, cast_shadow=True)
    v35.add_point_light(c_lights, "Light_Shadow_02_StarDome2", (0.0, 32.0, 15.8), 13200, (1.0, 0.78, 0.46), radius=1.6, cast_shadow=True)
    v35.add_point_light(c_lights, "Light_Shadow_03_Dome3",     (0.0, 48.0, 13.8),  8400, (1.0, 0.74, 0.40), radius=1.3, cast_shadow=True)
    v35.add_point_light(c_lights, "Light_Shadow_04_RiftGate",  (0.0, 61.2,  7.2),  7400, (0.34, 0.68, 1.0), radius=1.4, cast_shadow=True)

    v35.add_point_light(c_lights, "Fill_AstrolabePit", (0.0, 32.0,  4.45), 4200, (0.36, 0.66, 1.0), radius=2.0, cast_shadow=False)
    v35.add_point_light(c_lights, "Fill_EntryStairs",  (0.0,  5.2,  6.20), 3200, (1.0, 0.76, 0.44), radius=1.2, cast_shadow=False)
    v35.add_point_light(c_lights, "Fill_Oculus_Dome2", (0.0, 32.0, 21.60), 3600, (1.0, 0.85, 0.56), radius=1.9, cast_shadow=False)
    for wy in (12.0, 20.0, 28.0, 36.0, 44.0, 52.0):
        v35.add_point_light(c_lights, f"Sconce_1F_W_{int(wy)}", (-19.5, wy, 3.1), 1150, (1.0, 0.68, 0.30), radius=0.45, cast_shadow=False)
        v35.add_point_light(c_lights, f"Sconce_1F_E_{int(wy)}", ( 19.5, wy, 3.1), 1150, (0.38, 0.88, 0.76), radius=0.45, cast_shadow=False)
        v35.add_point_light(c_lights, f"Sconce_2F_W_{int(wy)}", (-12.5, wy, 9.2), 1450, (1.0, 0.74, 0.40), radius=0.55, cast_shadow=False)
        v35.add_point_light(c_lights, f"Sconce_2F_E_{int(wy)}", ( 12.5, wy, 9.2), 1450, (1.0, 0.74, 0.40), radius=0.55, cast_shadow=False)
    for sx in (-22.0, 22.0):
        v35.add_point_light(c_lights, f"Sconce_StairS_{int(sx)}", (sx,  5.0, 7.6), 1400, (1.0, 0.76, 0.44), radius=0.5, cast_shadow=False)
        v35.add_point_light(c_lights, f"Sconce_StairN_{int(sx)}", (sx, 60.0, 7.6), 1400, (1.0, 0.76, 0.44), radius=0.5, cast_shadow=False)

    # ==========================================================================
    # H. SAVE V3.7 MASTER .BLEND & EXPORT UPDATED UE5 FBXS + INSTANCE MANIFEST!
    # ==========================================================================
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"[SANCTUM-V37] Saved Junction Master Blend -> {OUT_BLEND}", flush=True)

    def export_fbx_objects(objs, filename: str):
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.hide_viewport = False
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        out_f = FBX_DIR / filename
        bpy.ops.export_scene.fbx(
            filepath=str(out_f),
            use_selection=True,
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_ALL",
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            use_mesh_modifiers=True,
            add_leaf_bones=False,
        )
        print(f"[SANCTUM-V37] Exported FBX -> {out_f.name} ({out_f.stat().st_size // 1024} KB)", flush=True)

    export_fbx_objects([obj_fl], "SM_PM_Floor_Main.fbx")
    export_fbx_objects([obj_st, obj_ucx], "SM_PM_Stairs_All.fbx")
    export_fbx_objects([obj_wl], "SM_PM_Walls_And_Galleries.fbx")
    for proto_name, proto_me in [
        ("SM_PM_Dome_Std16x16.fbx",         me_dome_std),
        ("SM_PM_Dome_Star16x16.fbx",        me_dome_star),
        ("SM_PM_Vault_End16x8.fbx",         me_vault_end),
        ("SM_PM_Vault_Side1F_8x8.fbx",      me_side_1f),
        ("SM_PM_Vault_Side2FIn_8x8.fbx",    me_side_2f_i),
        ("SM_PM_Vault_Side2FOut_8x8.fbx",   me_side_2f_o),
        ("SM_PM_Vault_Transept2F_8x16.fbx", me_transept_2f),
    ]:
        tmp = bpy.data.objects.new(proto_name[:-4], proto_me)
        scene.collection.objects.link(tmp)
        tmp.location = Vector((0.0, 0.0, 0.0))
        export_fbx_objects([tmp], proto_name)
        bpy.data.objects.remove(tmp, do_unlink=True)

    manifest = {"columns": [], "balustrades": [], "domes": []}
    for o in c_piers.objects:
        manifest["columns"].append({"name": o.name, "mesh": o.data.name, "loc": [round(v, 4) for v in o.location], "rot_deg": [round(math.degrees(a), 2) for a in o.rotation_euler], "scale": [round(v, 4) for v in o.scale]})
    for o in c_rails.objects:
        manifest["balustrades"].append({"name": o.name, "mesh": o.data.name, "loc": [round(v, 4) for v in o.location], "rot_deg": [round(math.degrees(a), 2) for a in o.rotation_euler], "scale": [round(v, 4) for v in o.scale]})
    for o in c_domes.objects:
        manifest["domes"].append({"name": o.name, "mesh": o.data.name, "loc": [round(v, 4) for v in o.location]})
    (ARCH_DIR / "sanctum_v37_ue5_instance_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    # ==========================================================================
    # I. RENDER 5 HIGH-RES VERIFICATION SHOTS (MATCHING USER'S EXACT VIEW + CLOSE-UPS OF ALL 3 RED CIRCLES!)
    # ==========================================================================
    cam_data = bpy.data.cameras.new("V37Cam")
    cam_data.clip_end = 300.0
    cam_obj = bpy.data.objects.new("V37Cam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.cycles.samples = 64

    shots = [
        # Exact same camera angle as User's annotated screenshots for 1:1 Before/After comparison!
        ("QA37_01_GrandEntry_BeforeAfter",      (  0.0,  1.2, 4.65), (  0.0, 34.0,  6.20), 22.0),
        # Close-up of Image-2 Fix: Molded 3-Tier Gothic Crown Cap on Tas-de-Charge (ZERO raw cut face!)
        ("QA37_02_Closeup_TasDeCharge_Vaults",  ( -1.6, 15.2, 7.60), ( -8.0, 24.0, 10.65), 32.0),
        # Close-up of Image-1 Fix: Open 16m Coffered Stone & Brass 1F Transept Transition Hall (ZERO hanging corner at Y=32!)
        ("QA37_03_Closeup_Transept1F_Coffered", ( -2.0, 25.5, 2.45), (-11.5, 33.0,  4.45), 24.0),
        # Close-up of 1F Wall-to-Pier Junction + Floor Grounding
        ("QA37_04_Closeup_FloorBase_Grounding", ( -3.5, 11.4, 1.45), ( -8.0, 16.0,  0.55), 36.0),
        # Close-up of 2F Gallery Crown Caps & Colonnade
        ("QA37_05_2F_Colonnade_Junctions",      (-12.2, 10.8, 7.80), (-11.0, 44.0,  8.50), 20.0),
    ]
    for sname, loc, tgt, lens in shots:
        cam_obj.location = Vector(loc)
        cam_data.lens = lens
        cam_obj.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        out_png = REV_DIR / f"{sname}.png"
        scene.render.filepath = str(out_png)
        bpy.ops.render.render(write_still=True)
        shutil.copy2(out_png, ART_DIR / f"{sname}.png")
        print(f"[SANCTUM-V37] Rendered {sname}", flush=True)

    print("SANCTUM_V37_JUNCTIONS_ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
