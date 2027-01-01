"""FPSGAME PlanarMarket V3.9 — Full Hero Sanctum Assembly!
Integrates ALL Batch-1 + Batch-2 Meshy 80k-Quad Hero Assets + User's V3.9 Structural Refinements:
  1. Sculpted Weathered-Stone & Patinated-Bronze Column Impost Junction (User Image 1 Fix):
     - Replaces flat bright-gold square plate on column impost top w/ layered carved weathered stone deck,
       4 sculpted Gothic corner broaches/spurs bridging square->circle, recessed dark-bronze perimeter cornice,
       and rich mottled dark-bronze patina visible in BOTH Blender Viewport/Eevee & Cycles/UE5!
  2. True Diagonal Sloped-Soffit 2F Staircases + Exact-Slope Secondary-Developed Meshy Handrails (User Image 2 Fix):
     - Cuts away blocky overhanging belly under North U-Turn Upper Flight & South Side 2F Stairs into sleek
       38cm diagonal marble waist slabs + brass soffit moldings + smooth sloped carved-stone stringers!
     - Installs exact-slope Z-sheared Meshy balustrades (SM_PM_Balustrade_StairU_525m & StairSouth_588m)
       with plumb vertical balusters transitioning seamlessly onto Mid-Landings, North Wall & 2F Top Return Guardrails!
  3. Complete Batch-2 Meshy 80k-Quad Hero Asset Assembly (16-Piece Kit):
     - 3x Mirror-Symmetrized 4-Chain Hero Crown Chandeliers (SM_PM_HeroChandelier_4Chain + forged DropChain_1m
       anchored physically into Dome #1/#2/#3 ceiling apex keystone medallions + glowing candle flames!)
     - 12x Hollow Carved Gothic Stone Portal Archways (SM_PM_PortalStoneArch) framing ALL 12 1F Side Alcoves 1:1!
     - 1x Monumental North Rift Sealed Great Gate (SM_PM_NorthRiftSealGate, 11.4x14.1m) on North Apse dais w/ sapphire rift glow!
     - 32x Gothic Wrought-Bronze Wall Lanterns (SM_PM_GothicWallLantern) w/ warm glowing glass mounted flush on 1F/2F pilasters & piers!
"""
from __future__ import annotations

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
import build_sanctum_v37_junctions_blender as v37
import build_sanctum_v38_smooth_detail_blender as v38

SRC_ROOT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/PlanarMarket_V32")
ARCH_DIR  = SRC_ROOT / "04_Architecture"
FBX_DIR   = ARCH_DIR / "FBX_UE5"
KIT_BLEND = SRC_ROOT / "06_MeshyAssets" / "PM_Meshy_Refined_Kit_Library.blend"
OUT_BLEND = ARCH_DIR / "PM_Sanctum_V39_FullHero_Master.blend"
REV_DIR   = Path("F:/FPSGAMEData/ArtReviews/WorldGeneration/PlanarMarket_V39_20261231")
ART_DIR   = Path(r"C:\Users\allan\.gemini\antigravity\brain\22c19259-6558-46fe-ae09-7d15043f3b40")

REV_DIR.mkdir(parents=True, exist_ok=True)
FBX_DIR.mkdir(parents=True, exist_ok=True)


# ==============================================================================
# 1. ENHANCED WEATHERED PATINATED BRONZE (RICH WEAR IN BOTH VIEWPORT/EEVEE & CYCLES!)
# ==============================================================================
def build_weathered_cathedral_bronze(name: str, base_rgb: tuple[float, float, float],
                                     tarnish_rgb: tuple[float, float, float],
                                     rgh_min: float = 0.24, rgh_max: float = 0.56, ao_dist: float = 0.55) -> bpy.types.Material:
    """Rich weathered cathedral bronze with visible oxidation mottling, rubbed edges & micro-pitting
    that holds realistic aged metallic depth in BOTH Cycles AND Blender Material Preview / Eevee / UE5!"""
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out  = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    # Macro patina & hand-rubbed oxidation mottling (visible in viewport even without heavy AO!)
    n_macro = nt.nodes.new("ShaderNodeTexNoise")
    n_macro.inputs["Scale"].default_value = 3.4
    n_macro.inputs["Detail"].default_value = 8.0
    n_macro.inputs["Roughness"].default_value = 0.68
    n_macro.inputs["Distortion"].default_value = 0.45
    nt.links.new(geom.outputs["Position"], n_macro.inputs["Vector"])

    n_micro = nt.nodes.new("ShaderNodeTexNoise")
    n_micro.inputs["Scale"].default_value = 32.0
    n_micro.inputs["Detail"].default_value = 6.0
    n_micro.inputs["Roughness"].default_value = 0.60
    nt.links.new(geom.outputs["Position"], n_micro.inputs["Vector"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 14
    ao.inputs["Distance"].default_value = ao_dist

    # Combine macro mottling (0.35..1.0) * AO -> authentic weathered tarnish mask
    mr_n = nt.nodes.new("ShaderNodeMapRange")
    mr_n.clamp = True
    mr_n.inputs["From Min"].default_value = 0.28
    mr_n.inputs["From Max"].default_value = 0.74
    mr_n.inputs["To Min"].default_value = 0.32
    mr_n.inputs["To Max"].default_value = 1.0
    nt.links.new(n_macro.outputs["Fac"], mr_n.inputs["Value"])

    pat = nt.nodes.new("ShaderNodeMath")
    pat.operation = "MULTIPLY"
    nt.links.new(ao.outputs["AO"], pat.inputs[0])
    nt.links.new(mr_n.outputs["Result"], pat.inputs[1])

    col_mix = nt.nodes.new("ShaderNodeMix")
    col_mix.data_type = "RGBA"
    nt.links.new(pat.outputs["Value"], col_mix.inputs["Factor"])
    col_mix.inputs["A"].default_value = (*tarnish_rgb, 1.0)
    col_mix.inputs["B"].default_value = (*base_rgb, 1.0)
    nt.links.new(col_mix.outputs["Result"], bsdf.inputs["Base Color"])

    mr_met = nt.nodes.new("ShaderNodeMapRange")
    mr_met.clamp = True
    mr_met.inputs["From Min"].default_value = 0.15
    mr_met.inputs["From Max"].default_value = 0.85
    mr_met.inputs["To Min"].default_value = 0.58
    mr_met.inputs["To Max"].default_value = 0.92
    nt.links.new(pat.outputs["Value"], mr_met.inputs["Value"])
    nt.links.new(mr_met.outputs["Result"], bsdf.inputs["Metallic"])

    mr_rgh = nt.nodes.new("ShaderNodeMapRange")
    mr_rgh.clamp = True
    mr_rgh.inputs["From Min"].default_value = 0.15
    mr_rgh.inputs["From Max"].default_value = 0.90
    mr_rgh.inputs["To Min"].default_value = rgh_max
    mr_rgh.inputs["To Max"].default_value = rgh_min
    nt.links.new(pat.outputs["Value"], mr_rgh.inputs["Value"])
    nt.links.new(mr_rgh.outputs["Result"], bsdf.inputs["Roughness"])

    # Fine forged pitting + macro wear bump
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.24
    bump.inputs["Distance"].default_value = 0.0025
    nt.links.new(n_micro.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


# ==============================================================================
# 2. USER IMAGE 1 FIX: SCULPTED WEATHERED-STONE IMPOST & CORNER BROACHES (ZERO FLAT GOLD PLATE!)
# ==============================================================================
def add_sculpted_tas_de_charge_v39(bm, uv_lay, cx: float, cy: float, z_abacus: float, r_abacus: float,
                                   mat_stone: int, mat_brass: int, mat_bronze: int, mat_dark_marble: int,
                                   is_main_nave: bool = True):
    """USER IMAGE 1 FIX:
    - Eliminates the thin flat bright-gold square plate on top of the column capital impost!
    - Replaces it w/ thick weathered carved stone impost decks, dark oil-rubbed bronze perimeter recess moldings,
      a beveled octagonal stone transition plinth, 4 sculpted Gothic corner broaches/spurs bridging the square corners
      organically into the 48-segment fluted Tas-de-Charge drum, and a recessed dark-bronze circular astragal collar!"""
    z0 = z_abacus - 0.02
    # 1) Recessed dark oil-rubbed bronze necking groove atop Meshy abacus
    v35.add_box_uv(bm, uv_lay, cx - r_abacus - 0.02, cx + r_abacus + 0.02, cy - r_abacus - 0.02, cy + r_abacus + 0.02, z0, z0 + 0.045, mat_bronze, 2.0, 2.0)
    # 2) Heavy Carved Weathered-Ashlar Impost Tier 1 & Tier 2 (rich v3.2 stone relief & mortar seams!)
    v35.add_box_uv(bm, uv_lay, cx - r_abacus + 0.01, cx + r_abacus - 0.01, cy - r_abacus + 0.01, cy + r_abacus - 0.01, z0 + 0.045, z0 + 0.21, mat_stone, 2.8, 2.2)
    # Dark oil-rubbed bronze shadow Reveal band between Tier 1 & Tier 2
    v35.add_box_uv(bm, uv_lay, cx - r_abacus + 0.05, cx + r_abacus - 0.05, cy - r_abacus + 0.05, cy + r_abacus - 0.05, z0 + 0.21, z0 + 0.245, mat_bronze, 2.0, 2.0)
    # Tier 2 Carved Stone Impost Deck (WEATHERED STONE TOP, NOT FLAT GOLD!)
    r_deck = r_abacus - 0.03
    v35.add_box_uv(bm, uv_lay, cx - r_deck, cx + r_deck, cy - r_deck, cy + r_deck, z0 + 0.245, z0 + 0.375, mat_stone, 2.6, 2.2)
    # Crisp 3.5cm patinated antique-bronze perimeter edge molding ONLY (frame around stone, NEVER covering top!)
    edge_w = 0.045
    for fx0, fx1, fy0, fy1 in [
        (cx - r_deck - 0.015, cx + r_deck + 0.015, cy - r_deck - 0.015, cy - r_deck + edge_w),
        (cx - r_deck - 0.015, cx + r_deck + 0.015, cy + r_deck - edge_w, cy + r_deck + 0.015),
        (cx - r_deck - 0.015, cx - r_deck + edge_w, cy - r_deck + edge_w, cy + r_deck - edge_w),
        (cx + r_deck - edge_w, cx + r_deck + 0.015, cy - r_deck + edge_w, cy + r_deck - edge_w),
    ]:
        v35.add_box_uv(bm, uv_lay, fx0, fx1, fy0, fy1, z0 + 0.345, z0 + 0.382, mat_brass, 2.0, 2.0)

    # 3) Sculpted Beveled Dark-Marble & Stone Octagonal Transition Plinth + 4 Corner Gothic Stone Broaches/Spurs!
    z_f0 = z0 + 0.375
    r_bot = r_abacus * 0.80
    # Octagonal chamfered stone plinth seating solidly onto the square stone deck (bridges square -> round!)
    v37.add_octagonal_frustum(bm, uv_lay, cx, cy, z_f0, z_f0 + 0.065, r_deck * 0.96, r_bot + 0.14, mat_dark_marble, rot_deg=22.5)
    v37.add_octagonal_frustum(bm, uv_lay, cx, cy, z_f0 + 0.065, z_f0 + 0.155, r_bot + 0.14, r_bot + 0.06, mat_stone, rot_deg=22.5)
    # 4 Carved Gothic Stone Corner Spurs/Broaches filling the 4 diagonal corners of the square impost deck organically!
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            # Stepped beveled triangular spur pyramid sitting in each square corner
            px_out, py_out = cx + sx * (r_deck - 0.07), cy + sy * (r_deck - 0.07)
            px_in,  py_in  = cx + sx * (r_bot * 0.62),  cy + sy * (r_bot * 0.62)
            v35.add_box_uv(bm, uv_lay, min(px_out, px_in), max(px_out, px_in), min(py_out, py_in), max(py_out, py_in),
                           z_f0, z_f0 + 0.075, mat_stone, 2.4, 2.4)
            px_m, py_m = cx + sx * (r_deck - 0.16), cy + sy * (r_deck - 0.16)
            v35.add_box_uv(bm, uv_lay, min(px_m, px_in), max(px_m, px_in), min(py_m, py_in), max(py_m, py_in),
                           z_f0 + 0.075, z_f0 + 0.145, mat_stone, 2.4, 2.4)
            # Small dark-bronze corner stud cap
            v35.add_box_uv(bm, uv_lay, px_out - 0.05, px_out + 0.05, py_out - 0.05, py_out + 0.05,
                           z_f0 + 0.075, z_f0 + 0.095, mat_bronze, 2.0, 2.0)

    # 4) 48-Segment Smooth Curved Fluted Stone Tas-de-Charge Drum + Molded Crown & 45-deg Inward Saddle Cap!
    h_fan = 1.10 if is_main_nave else 0.86
    r_add_max = 0.36 if is_main_nave else 0.25
    n_rings, n_seg = 14, 48
    rings_v = []
    for ir in range(n_rings + 1):
        t = ir / float(n_rings)
        rad = r_bot + r_add_max * (t ** 1.55)
        zz = z_f0 + h_fan * t
        ring = []
        for k in range(n_seg):
            ang = 2.0 * math.pi * k / n_seg
            lobe = 1.0 + (0.04 + 0.035 * t) * math.cos(8.0 * ang)
            ring.append(bm.verts.new(Vector((cx + rad * lobe * math.cos(ang), cy + rad * lobe * math.sin(ang), zz))))
        rings_v.append(ring)

    for ir in range(n_rings):
        rA, rB = rings_v[ir], rings_v[ir + 1]
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            f = bm.faces.new((rA[k], rA[kn], rB[kn], rB[k]))
            f.normal_update()
            f.material_index = mat_stone
            f.smooth = True
            for lp in f.loops:
                co = lp.vert.co
                lp[uv_lay].uv = (math.atan2(co.y - cy, co.x - cx) * r_bot / 2.2, co.z / 2.2)

    # Recessed dark-bronze circular astragal collar hugging drum base
    v38.add_smooth_circular_frustum(bm, uv_lay, cx, cy, z_f0 + 0.14, z_f0 + 0.185, r_bot + 0.08, r_bot + 0.04, mat_bronze, 48)
    # 48-seg 3-tier Gothic Crown Cornice & 45-deg Inward Stone Saddle Cap
    z_c = z_f0 + h_fan
    r_top = r_bot + r_add_max
    v38.add_smooth_circular_frustum(bm, uv_lay, cx, cy, z_c - 0.04, z_c + 0.03, r_top * 0.99, r_top * 1.04, mat_bronze, 48)
    v38.add_smooth_circular_frustum(bm, uv_lay, cx, cy, z_c + 0.03, z_c + 0.12, r_top * 1.04, r_top * 1.11, mat_stone,  48)
    v38.add_smooth_circular_frustum(bm, uv_lay, cx, cy, z_c + 0.12, z_c + 0.18, r_top * 1.11, r_top * 1.11, mat_stone,  48)
    v38.add_smooth_circular_frustum(bm, uv_lay, cx, cy, z_c + 0.18, z_c + 0.22, r_top * 1.12, r_top * 1.09, mat_brass,  48)
    v38.add_smooth_circular_frustum(bm, uv_lay, cx, cy, z_c + 0.22, z_c + 0.48, r_top * 1.07, r_top * 0.72, mat_stone,  48)
    v38.add_smooth_circular_frustum(bm, uv_lay, cx, cy, z_c + 0.48, z_c + 0.74, r_top * 0.72, r_top * 0.42, mat_stone,  48)


# ==============================================================================
# 3. USER IMAGE 2 FIX: DIAGONAL SLOPED-SOFFIT STAIRCASE BUILDER (ZERO BLOCK BELLY!)
# ==============================================================================
def add_sloped_soffit_stair_flight(
    bm: bmesh.types.BMesh, uv_lay, bm_ucx: bmesh.types.BMesh,
    x0: float, x1: float, y_start: float, dir_y: float,
    z_start: float, step_h: float, step_d: float, n_steps: int,
    mat_stair: int, mat_brass: int, mat_trim: int,
    sloped_soffit: bool = True, waist_thick: float = 0.38,
):
    """Architectural Gothic Staircase Builder:
    - When sloped_soffit=True: cuts away the ugly horizontal rectangular block belly along the exact diagonal
      staircase slope (waist_thick=0.38m structural slab + sleek carved stone/brass underside soffit trim!).
    - Always creates a matching smooth UCX collision ramp for buttery-smooth UE5 character locomotion!"""
    run_tot = n_steps * step_d
    rise_tot = n_steps * step_h
    slope = rise_tot / max(1e-5, run_tot)

    for i in range(n_steps):
        ya = y_start + dir_y * (i * step_d)
        yb = y_start + dir_y * ((i + 1) * step_d)
        y_lo, y_hi = min(ya, yb), max(ya, yb)
        z_t = z_start + (i + 1) * step_h
        if sloped_soffit:
            # Diagonal cut underside matching the exact stair pitch!
            z_b_a = max(z_start - 0.18, z_start + slope * (i * step_d) - waist_thick)
            z_b_b = max(z_start - 0.18, z_start + slope * ((i + 1) * step_d) - waist_thick)
            # 8-vertex trapezoidal step prism (flat tread on top, crisp diagonal soffit underneath!)
            p_ya, p_yb = ya, yb
            vs = [
                bm.verts.new((x0, p_ya, z_b_a)), bm.verts.new((x1, p_ya, z_b_a)),
                bm.verts.new((x1, p_yb, z_b_b)), bm.verts.new((x0, p_yb, z_b_b)),
                bm.verts.new((x0, p_ya, z_t)),   bm.verts.new((x1, p_ya, z_t)),
                bm.verts.new((x1, p_yb, z_t)),   bm.verts.new((x0, p_yb, z_t)),
            ]
            for fi in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]:
                f = bm.faces.new([vs[k] for k in fi])
                f.normal_update()
                f.material_index = mat_stair
                f.smooth = False
                n = f.normal
                for lp in f.loops:
                    co = lp.vert.co
                    if abs(n.x) > 0.5:
                        lp[uv_lay].uv = (co.y / 3.2, co.z / 2.4)
                    elif abs(n.y) > 0.5:
                        lp[uv_lay].uv = (co.x / 3.2, co.z / 2.4)
                    else:
                        lp[uv_lay].uv = (co.x / 3.2, co.y / 3.2)
        else:
            v35.add_box_uv(bm, uv_lay, x0, x1, y_lo, y_hi, z_start, z_t, mat_stair, 3.2, 2.4, True)

        # Crisp antique-brass stair tread nosing strip on every step!
        y_n0 = ya
        y_n1 = ya + dir_y * 0.045
        v35.add_box_uv(bm, uv_lay, x0 + 0.01, x1 - 0.01, min(y_n0, y_n1), max(y_n0, y_n1), z_t - 0.025, z_t + 0.004, mat_brass, 2.0, 2.0)

    # Smooth UCX ramp collision mesh
    y_end = y_start + dir_y * run_tot
    v_ucx = [
        bm_ucx.verts.new((x0, y_start, z_start - 0.20)), bm_ucx.verts.new((x1, y_start, z_start - 0.20)),
        bm_ucx.verts.new((x1, y_end,   z_start + rise_tot - 0.20)), bm_ucx.verts.new((x0, y_end, z_start + rise_tot - 0.20)),
        bm_ucx.verts.new((x0, y_start, z_start)), bm_ucx.verts.new((x1, y_start, z_start)),
        bm_ucx.verts.new((x1, y_end,   z_start + rise_tot)), bm_ucx.verts.new((x0, y_end, z_start + rise_tot)),
    ]
    for fi in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]:
        bm_ucx.faces.new([v_ucx[k] for k in fi])


def add_parallel_sloped_stringer(bm, uv_lay, x0: float, x1: float, y0: float, y1: float,
                                 z_bot0: float, z_bot1: float, z_top0: float, z_top1: float,
                                 mat_stone: int, mat_brass: int):
    """True parallel diagonal stone & patinated-bronze staircase stringer beam (BOTH top & bottom follow the exact stair slope -> ZERO hanging belly!)."""
    vs = [
        bm.verts.new((x0, y0, z_bot0)), bm.verts.new((x1, y0, z_bot0)),
        bm.verts.new((x1, y1, z_bot1)), bm.verts.new((x0, y1, z_bot1)),
        bm.verts.new((x0, y0, z_top0)), bm.verts.new((x1, y0, z_top0)),
        bm.verts.new((x1, y1, z_top1)), bm.verts.new((x0, y1, z_top1)),
    ]
    for fi in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]:
        f = bm.faces.new([vs[k] for k in fi])
        f.normal_update()
        f.material_index = mat_stone
        f.smooth = False
        for lp in f.loops:
            co = lp.vert.co
            lp[uv_lay].uv = (co.y / 3.0, co.z / 2.4) if abs(f.normal.x) > 0.5 else (co.x / 3.0, co.y / 3.0)
    # Crisp patinated-bronze top cap & underside edge molding!
    for zb_o0, zb_o1, zt_o0, zt_o1 in [
        (z_top0 - 0.045, z_top1 - 0.045, z_top0 + 0.008, z_top1 + 0.008),
        (z_bot0 - 0.015, z_bot1 - 0.015, z_bot0 + 0.035, z_bot1 + 0.035),
    ]:
        vb = [
            bm.verts.new((x0 - 0.018, y0, zb_o0)), bm.verts.new((x1 + 0.018, y0, zb_o0)),
            bm.verts.new((x1 + 0.018, y1, zb_o1)), bm.verts.new((x0 - 0.018, y1, zb_o1)),
            bm.verts.new((x0 - 0.018, y0, zt_o0)), bm.verts.new((x1 + 0.018, y0, zt_o0)),
            bm.verts.new((x1 + 0.018, y1, zt_o1)), bm.verts.new((x0 - 0.018, y1, zt_o1)),
        ]
        for fi in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]:
            f = bm.faces.new([vb[k] for k in fi])
            f.material_index = mat_brass


# ==============================================================================
# 4. MAIN V3.9 FULL HERO BUILDER, FBX EXPORT & 8 HIGH-RES CYCLES VERIFICATION SHOTS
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
    c_hero2  = v35.make_collection("08_MESHY_BATCH2_HERO_PROPS")
    c_lights = v35.make_collection("09_SANCTUM_LIGHTING_4SHADOW")

    # AAA V3.9 Materials (Weathered Cathedral Bronze + Mirror-Flat Veined Marble + True Geometric AO!)
    m_floor = v35.build_v32_material("MI_PM_V32_Floor_Marble", "Floor", albedo_tint=0.42, bump_dist_m=0.012,
                                     is_polished_marble=True, clearcoat_weight=0.65, ao_mix=0.35, normal_strength=0.72)
    v37.inject_floor_column_contact_ao(m_floor, [])
    v38.inject_geometric_ao_and_micrograin(m_floor, ao_dist=0.65, ao_min=0.58, is_polished_marble_floor=True)

    m_plinth_marble = v35.build_v32_material("MI_PM_V37_PlinthMarble", "Floor", albedo_tint=0.34, bump_dist_m=0.010,
                                             is_polished_marble=True, clearcoat_weight=0.50, ao_mix=0.40, normal_strength=0.75)
    v38.inject_geometric_ao_and_micrograin(m_plinth_marble, ao_dist=0.45, ao_min=0.60, is_polished_marble_floor=True)

    m_vault = v35.build_v32_material("MI_PM_V32_Vault_Ashlar", "Vault", albedo_tint=0.42, bump_dist_m=0.026,
                                     is_polished_marble=False, ao_mix=0.46, normal_strength=1.18)
    v38.inject_geometric_ao_and_micrograin(m_vault, ao_dist=0.85, ao_min=0.52)

    m_wall  = v35.build_v32_material("MI_PM_V32_Wall_Carved",  "Wall",  albedo_tint=0.40, bump_dist_m=0.030,
                                     is_polished_marble=False, damp_base_z=1.55, ao_mix=0.45, normal_strength=1.22)
    v38.inject_geometric_ao_and_micrograin(m_wall, ao_dist=0.78, ao_min=0.52)

    m_stair = v35.build_v32_material("MI_PM_V32_Stair_Marble", "Stair", albedo_tint=0.44, bump_dist_m=0.014,
                                     is_polished_marble=True, clearcoat_weight=0.34, ao_mix=0.38, normal_strength=0.88)
    v38.inject_geometric_ao_and_micrograin(m_stair, ao_dist=0.50, ao_min=0.58)

    m_trim_stone = v35.build_v32_material("MI_PM_TrimStone", "Wall", albedo_tint=0.38, bump_dist_m=0.018,
                                          is_polished_marble=False, damp_base_z=0.45, ao_mix=0.44, normal_strength=1.08)
    v38.inject_geometric_ao_and_micrograin(m_trim_stone, ao_dist=0.60, ao_min=0.52)

    # Upgraded Weathered Mottled Cathedral Bronze (rich aging in BOTH Viewport/Eevee & Cycles!)
    m_brass  = build_weathered_cathedral_bronze("MI_PM_AntiqueBrass",        base_rgb=(0.58, 0.43, 0.19), tarnish_rgb=(0.15, 0.11, 0.05), rgh_min=0.24, rgh_max=0.54, ao_dist=0.50)
    m_bronze = build_weathered_cathedral_bronze("MI_PM_DarkBronzeGrounding", base_rgb=(0.19, 0.14, 0.09), tarnish_rgb=(0.06, 0.04, 0.03), rgh_min=0.38, rgh_max=0.66, ao_dist=0.40)

    m_rift_glow = v35.build_portal_veil_material("MI_PM_RiftPortalGlow", (0.04, 0.15, 0.42), (0.28, 0.74, 1.0), strength=2.6)
    m_warm_port = v35.build_portal_veil_material("MI_PM_GuildPortalWarm", (0.06, 0.03, 0.015), (0.38, 0.20, 0.07), strength=0.62)
    m_cool_port = v35.build_portal_veil_material("MI_PM_GuildPortalCool", (0.015, 0.05, 0.06), (0.08, 0.32, 0.30), strength=0.62)
    m_oculus    = v35.build_simple_material("MI_PM_StarOculusGlow", (0.95, 0.82, 0.58, 1.0), roughness=0.25, emission=(0.98, 0.82, 0.52, 1.0), em_str=1.5)
    for m_em in (m_rift_glow, m_warm_port, m_cool_port, m_oculus):
        if hasattr(m_em, "cycles"):
            m_em.cycles.emission_sampling = "NONE"

    # ==========================================================================
    # A. 01_MAIN_SHELL_FLOOR (96-Seg Pit + Zero-Gap Entry Terrace + 26 Grounding Plinths)
    # ==========================================================================
    bm_fl = bmesh.new()
    uv_fl = bm_fl.loops.layers.uv.new("UVMap")

    v35.add_box_uv(bm_fl, uv_fl, -24.0, -6.0,   0.0,  64.0, -0.80, 0.0, 0, 4.0, 4.0, False)
    v35.add_box_uv(bm_fl, uv_fl,   6.0, 24.0,   0.0,  64.0, -0.80, 0.0, 0, 4.0, 4.0, False)
    v35.add_box_uv(bm_fl, uv_fl,  -6.0,  6.0,   0.0,  26.0, -0.80, 0.0, 0, 4.0, 4.0, False)
    v35.add_box_uv(bm_fl, uv_fl,  -6.0,  6.0,  38.0,  64.0, -0.80, 0.0, 0, 4.0, 4.0, False)

    N_CIR = 96
    cx_p, cy_p, r_pit = 0.0, 32.0, 5.00
    for k in range(N_CIR):
        a0, a1 = 2.0 * math.pi * k / N_CIR, 2.0 * math.pi * (k + 1) / N_CIR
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
            ra, za = rings_pit[ri]; rb, zb = rings_pit[ri + 1]
            v0 = bm_fl.verts.new((cx_p + ra * math.cos(a0), cy_p + ra * math.sin(a0), za))
            v1 = bm_fl.verts.new((cx_p + ra * math.cos(a1), cy_p + ra * math.sin(a1), za))
            v2 = bm_fl.verts.new((cx_p + rb * math.cos(a1), cy_p + rb * math.sin(a1), zb))
            v3 = bm_fl.verts.new((cx_p + rb * math.cos(a0), cy_p + rb * math.sin(a0), zb))
            fp = bm_fl.faces.new((v0, v1, v2, v3)); fp.material_index = 0; fp.smooth = (abs(za - zb) > 0.05)
            for lp in fp.loops:
                lp[uv_fl].uv = (lp.vert.co.x / 4.0, lp.vert.co.y / 4.0)
        vc_pit = bm_fl.verts.new((cx_p, cy_p, -0.60))
        vf0 = bm_fl.verts.new((cx_p + 4.20 * math.cos(a0), cy_p + 4.20 * math.sin(a0), -0.60))
        vf1 = bm_fl.verts.new((cx_p + 4.20 * math.cos(a1), cy_p + 4.20 * math.sin(a1), -0.60))
        fd = bm_fl.faces.new((vf0, vf1, vc_pit)); fd.material_index = 0
        for lp in fd.loops:
            lp[uv_fl].uv = (lp.vert.co.x / 4.0, lp.vert.co.y / 4.0)

    v35.add_box_uv(bm_fl, uv_fl, -24.0, 24.0, 0.0, 2.0, 0.0, 3.00, 0, 4.0, 4.0, True)
    for sgn in (-1.0, 1.0):
        tx_lo, tx_hi = (6.0, 21.0) if sgn > 0 else (-21.0, -6.0)
        v35.add_box_uv(bm_fl, uv_fl, tx_lo, tx_hi, 2.0, 6.96, 0.0, 3.00, 0, 4.0, 4.0, True)
        terrace_holes = [(sgn * 8.0 - 0.62, sgn * 8.0 + 0.62), (sgn * 16.0 - 0.32, sgn * 16.0 + 0.32)]
        for sx0, sx1 in v36.clear_intervals(tx_lo, tx_hi, terrace_holes):
            v35.add_box_uv(bm_fl, uv_fl, sx0, sx1, 6.96, 8.04, 0.0, 3.00, 0, 4.0, 4.0, True)
            v35.add_box_uv(bm_fl, uv_fl, sx0, sx1, 7.88, 8.09, 2.74, 2.86, 1, 2.0, 2.0)
            v35.add_box_uv(bm_fl, uv_fl, sx0, sx1, 7.78, 8.06, 3.00, 3.14, 2, 4.0, 2.4)
            v35.add_box_uv(bm_fl, uv_fl, sx0, sx1, 7.80, 8.04, 3.14, 3.16, 1, 2.0, 2.0)
        v35.add_box_uv(bm_fl, uv_fl, sgn * 8.0 - 0.64,  sgn * 8.0 + 0.64,  6.96, 7.52, 0.0, 3.00, 0, 4.0, 4.0, True)
        v35.add_box_uv(bm_fl, uv_fl, sgn * 16.0 - 0.34, sgn * 16.0 + 0.34, 6.96, 7.76, 0.0, 3.00, 0, 4.0, 4.0, True)
        v37.add_grounding_octagonal_plinth(bm_fl, uv_fl, sgn * 8.0,  8.0, 3.00, 0.66, mat_dark_marble=3, mat_stone=2, mat_brass=1, mat_bronze=4, is_2f=True)
        v37.add_grounding_octagonal_plinth(bm_fl, uv_fl, sgn * 16.0, 8.0, 3.00, 0.37, mat_dark_marble=3, mat_stone=2, mat_brass=1, mat_bronze=4, is_2f=True)
        cx0, cx1 = (6.02, 6.34) if sgn > 0 else (-6.34, -6.02)
        v35.add_box_uv(bm_fl, uv_fl, cx0, cx1, 2.00, 8.06, 3.00, 3.14, 2, 4.0, 2.4)
        v35.add_box_uv(bm_fl, uv_fl, cx0 + 0.02, cx1 - 0.02, 2.00, 8.06, 3.14, 3.16, 1, 2.0, 2.0)
        v38.add_rail_anchor_socket(bm_fl, uv_fl, sgn * (8.0 - 0.66),  7.92, 3.14, "X", -sgn, mat_stone=2, mat_brass=1, mat_bronze=4)
        v38.add_rail_anchor_socket(bm_fl, uv_fl, sgn * (8.0 + 0.66),  7.92, 3.14, "X", +sgn, mat_stone=2, mat_brass=1, mat_bronze=4)
        v38.add_rail_anchor_socket(bm_fl, uv_fl, sgn * (16.0 - 0.36), 7.92, 3.14, "X", -sgn, mat_stone=2, mat_brass=1, mat_bronze=4)
        v38.add_rail_anchor_socket(bm_fl, uv_fl, sgn * (16.0 + 0.36), 7.92, 3.14, "X", +sgn, mat_stone=2, mat_brass=1, mat_bronze=4)

    v35.add_box_uv(bm_fl, uv_fl, -8.0, 8.0, 56.0, 64.0, 0.0, 1.20, 0, 4.0, 4.0, True)
    v35.add_box_uv(bm_fl, uv_fl, -8.04, 8.04, 55.96, 56.10, 1.14, 1.20, 1, 2.0, 2.0)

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
        pts = [Vector((cx_p + r_ring * math.cos(2 * math.pi * k / 96.0), cy_p + r_ring * math.sin(2 * math.pi * k / 96.0), 0.008)) for k in range(97)]
        v35.sweep_molded_rib(bm_fl, uv_fl, pts, [Vector((0, 0, 1))] * 97, width=w_r, depth=0.014, mat_stone=1, mat_brass=1)

    for wx in (-8.0, 8.0):
        for wy, tag, bw, _, _ in v36.MAIN_PIERS_Y:
            v37.add_grounding_octagonal_plinth(bm_fl, uv_fl, wx, wy, 0.0, bw * 0.5, mat_dark_marble=3, mat_stone=2, mat_brass=1, mat_bronze=4, is_2f=False)
    for wx in (-16.0, 16.0):
        for wy in v36.PIER_D_Y:
            v37.add_grounding_octagonal_plinth(bm_fl, uv_fl, wx, wy, 0.0, 0.70, mat_dark_marble=3, mat_stone=2, mat_brass=1, mat_bronze=4, is_2f=False)

    bmesh.ops.recalc_face_normals(bm_fl, faces=bm_fl.faces)
    me_fl = bpy.data.meshes.new("SM_PM_Floor_Main_Mesh")
    bm_fl.to_mesh(me_fl)
    bm_fl.free()
    for m in (m_floor, m_brass, m_trim_stone, m_plinth_marble, m_bronze):
        me_fl.materials.append(m)
    obj_fl = v35.link_obj(bpy.data.objects.new("SM_PM_Floor_Main", me_fl), c_floor)

    # ==========================================================================
    # B. 02_MAIN_SHELL_STAIRS (USER IMAGE 2 FIX: DIAGONAL SLOPED-SOFFIT 2F STAIRS + SLOPED STRINGERS!)
    # ==========================================================================
    bm_st, bm_ucx = bmesh.new(), bmesh.new()
    uv_st = bm_st.loops.layers.uv.new("UVMap")

    # 1) Grand South Entry Staircase (15 steps, Z=3.00 -> 0.00, Y=2.00..8.00)
    v35.add_stair_flight(bm_st, uv_st, bm_ucx, -5.56, 5.56, 2.0, +1.0, 3.00, -0.20, 0.40, 15, 0, 1)
    for sx0, sx1 in [(-6.00, -5.56), (5.56, 6.00)]:
        v36.add_sloped_stringer(bm_st, uv_st, sx0, sx1, 2.00, 8.00, 0.0, 3.16, 0.16, 2, 1)
        v35.add_box_uv(bm_st, uv_st, sx0 - 0.02, sx1 + 0.02, 8.00, 8.20, 0.0, 0.16, 2, 4.0, 2.4)

    # 2) South Side 2F Staircases (SLOPED SOFFIT! Z=3.00 -> 6.00, Y=2.00 -> 7.88, + Parallel Sloped Stringer along X=±21.16!)
    for sgn in (-1.0, 1.0):
        x_in_s, x_out_s = (21.30, 23.98) if sgn > 0 else (-23.98, -21.30)
        add_sloped_soffit_stair_flight(bm_st, uv_st, bm_ucx, x_in_s, x_out_s, 2.00, +1.0, 3.00, +0.20, 0.392, 15,
                                       mat_stair=0, mat_brass=1, mat_trim=2, sloped_soffit=True, waist_thick=0.38)
        # Parallel diagonal stone & bronze stringer carrying SM_PM_Balustrade_StairSouth_588m along X=±21.16!
        xs0, xs1 = (21.02, 21.30) if sgn > 0 else (-21.30, -21.02)
        add_parallel_sloped_stringer(bm_st, uv_st, xs0, xs1, 2.00, 7.88, 2.62, 5.62, 3.16, 6.16, mat_stone=2, mat_brass=1)

    # 3) North U-Turn 2F Staircases (USER IMAGE 2 EXACT FIX! Upper flight diagonally cut w/ 38cm waist slab, ZERO hanging belly!)
    for sgn in (-1.0, 1.0):
        # Inner Lower Flight (X=±20.30..±21.86, Y=56.16 -> 61.41, Z=0.00 -> 3.00m, grounded on 1F floor!)
        xl0, xl1 = (20.30, 21.86) if sgn > 0 else (-21.86, -20.30)
        add_sloped_soffit_stair_flight(bm_st, uv_st, bm_ucx, xl0, xl1, 56.16, +1.0, 0.00, +0.20, 0.350, 15,
                                       mat_stair=0, mat_brass=1, mat_trim=2, sloped_soffit=False)
        # Outer Open-Edge Sloped Stringer for Lower Flight Balustrade (X=±20.02..±20.30, Y=56.16 -> 61.41, Z=0.16 -> 3.16)
        x_lo_s0, x_lo_s1 = (20.02, 20.30) if sgn > 0 else (-20.30, -20.02)
        v36.add_sloped_stringer(bm_st, uv_st, x_lo_s0, x_lo_s1, 56.16, 61.41, 0.0, 0.16, 3.16, 2, 1)

        # Solid Mid-Landing extended FLUSH to North Wall (Y=61.41..64.00, Z=0.00..3.00m -> ZERO dead 60cm gap!)
        x_ml0, x_ml1 = (20.02, 23.98) if sgn > 0 else (-23.98, -20.02)
        v35.add_box_uv(bm_st, uv_st, x_ml0, x_ml1, 61.41, 64.00, 0.0, 3.00, 0, 4.0, 4.0, True)
        # Horizontal Mid-Landing Guardrail Curb along X=±20.02..±20.30, Y=61.41..64.00!
        v35.add_box_uv(bm_st, uv_st, x_lo_s0, x_lo_s1, 61.41, 64.00, 3.00, 3.14, 2, 4.0, 2.4)
        v35.add_box_uv(bm_st, uv_st, x_lo_s0 + 0.02, x_lo_s1 - 0.02, 61.41, 64.00, 3.14, 3.16, 1, 2.0, 2.0)

        # Upper Flight (X=±22.14..±23.98, Y=61.41 -> 56.16 going South, Z=3.00 -> 6.00m — DIAGONAL SLOPED SOFFIT!)
        xu0, xu1 = (22.14, 23.98) if sgn > 0 else (-23.98, -22.14)
        add_sloped_soffit_stair_flight(bm_st, uv_st, bm_ucx, xu0, xu1, 61.41, -1.0, 3.00, +0.20, 0.350, 15,
                                       mat_stair=0, mat_brass=1, mat_trim=2, sloped_soffit=True, waist_thick=0.38)
        # True Parallel Diagonal Spine Stringer separating Upper & Lower flights (X=±21.86..±22.14, Y=61.41 -> 56.16, Z=3.16 -> 6.16!)
        x_sp0, x_sp1 = (21.86, 22.14) if sgn > 0 else (-22.14, -21.86)
        add_parallel_sloped_stringer(bm_st, uv_st, x_sp0, x_sp1, 61.41, 56.16, 2.62, 5.62, 3.16, 6.16, mat_stone=2, mat_brass=1)
        # Solid Spine Newel Plinth at Mid-Landing turn (Y=61.41..61.78, Z=0.00..3.16) anchoring the spine stringer cleanly!
        v35.add_box_uv(bm_st, uv_st, x_sp0, x_sp1, 61.41, 61.78, 0.0, 3.16, 2, 3.0, 2.4)

    # 4) North Apse Dais Steps (6 steps, Z=0.00 -> 1.20)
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
    # C. 03_MAIN_SHELL_WALLS_AND_GALLERIES (1:1 PortalArch Cutouts + Sculpted Imposts + Zero-Gap Sockets!)
    # ==========================================================================
    bm_wl = bmesh.new()
    uv_wl = bm_wl.loops.layers.uv.new("UVMap")

    for wall_x, thick, side_mat_port in [(-24.0, -1.0, 3), (24.0, +1.0, 4)]:
        sgn = 1.0 if thick > 0 else -1.0
        for bay in range(8):
            y0, y1 = bay * 8.0, (bay + 1) * 8.0
            ym = 0.5 * (y0 + y1)
            if 1 <= bay <= 6:
                # 1:1 Cutout matching Meshy Hollow SM_PM_PortalStoneArch inner opening (W=2.72m, spring=2.55m, crown=4.06m)!
                # multi_order=False so Meshy 80k-quad sculpted Gothic archway provides the hero carved stone surround!
                v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", wall_x, thick, y0, y1, 0.0, 6.00,
                                              open_w=2.72, open_z0=0.0, open_z_spring=2.55, open_z_crown=4.06,
                                              mat_wall=0, mat_trim=1, mat_brass=2, n_seg=64, multi_order=False)
                px_gl = wall_x + thick * 0.58
                v35.add_pointed_arch_fill_panel(bm_wl, uv_wl, "X", px_gl, ym, 2.74, -0.02, 2.55, 4.08, side_mat_port, n_seg=48)
                # Carved Dark-Marble Threshold Stone Slab + thin dark-bronze outer lip (replaces smooth metal top!)
                xs0, xs1 = min(wall_x - sgn * 0.36, px_gl), max(wall_x - sgn * 0.36, px_gl)
                v35.add_box_uv(bm_wl, uv_wl, xs0, xs1, ym - 1.48, ym + 1.48, 0.0, 0.055, 7, 2.8, 2.8)
                xe_lip = wall_x - sgn * 0.36
                v35.add_box_uv(bm_wl, uv_wl, min(xe_lip, xe_lip + sgn * 0.045), max(xe_lip, xe_lip + sgn * 0.045), ym - 1.50, ym + 1.50, 0.0, 0.060, 8, 2.0, 2.0)
                px_bk = wall_x + thick * 1.45
                v35.add_box_uv(bm_wl, uv_wl, min(wall_x + thick, px_bk), max(wall_x + thick, px_bk), y0 + 1.5, y1 - 1.5, 0.0, 5.2, 0, 4.0, 2.4)
            else:
                v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", wall_x, thick, y0, y1, 0.0, 6.00, 0.0, 0, 0, 0, 0, 1, 2)

            # 2F Clerestory Blind Arch + Carved Gothic Twin-Lancet & 48-Seg Rose Tracery
            v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", wall_x, thick * 0.52, y0, y1, 6.00, 13.00,
                                          open_w=3.80, open_z0=6.60, open_z_spring=9.10, open_z_crown=11.10,
                                          mat_wall=0, mat_trim=1, mat_brass=2, n_seg=64, multi_order=True)
            v38.add_2f_blind_arch_gothic_tracery(bm_wl, uv_wl, wall_x, sgn, ym, mat_stone=1, mat_brass=2, mat_bronze=8)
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
            for z0_c, z1_c, proj_c, w_mul, mat_c in [
                (8.98, 9.18, 0.54, 0.78, 1), (9.18, 9.42, 0.66, 0.88, 1), (9.42, 9.52, 0.70, 0.92, 8),
                (9.52, 9.78, 0.82, 1.00, 1), (9.78, 9.86, 0.84, 1.02, 2), (9.86, 10.12, 0.64, 0.84, 1),
            ]:
                xc_in = wall_x - sgn * proj_c
                v35.add_box_uv(bm_wl, uv_wl, min(wall_x, xc_in), max(wall_x, xc_in), wy - hw * w_mul, wy + hw * w_mul, z0_c, z1_c, mat_c, 3.0, 2.4)

    # South Entrance: 1:1 Cutout matching scaled Meshy SM_PM_PortalStoneArch (1.35x -> inner 3.70 x 5.50m) + Arrival Vestibule + Engaged South Pilasters!
    v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", 0.0, -1.0, -25.0, -8.0, 0.0, 14.00, 0.0, 0, 0, 0, 0, 1, 2)
    v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", 0.0, -1.0,   8.0, 25.0, 0.0, 14.00, 0.0, 0, 0, 0, 0, 1, 2)
    v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", 0.0, -1.0,  -8.0,  8.0, 0.0, 19.80,
                                  open_w=3.70, open_z0=3.00, open_z_spring=6.45, open_z_crown=8.50,
                                  mat_wall=0, mat_trim=1, mat_brass=2, n_seg=64, multi_order=False)
    # Dark-marble Arrival Threshold Stone Step right inside South Entrance Portal (Y = -0.65..+0.45, Z = 3.00..3.06m)
    v35.add_box_uv(bm_wl, uv_wl, -2.05, 2.05, -0.65, 0.45, 3.00, 3.055, 7, 2.8, 2.8)
    v35.add_box_uv(bm_wl, uv_wl, -2.08, 2.08,  0.42, 0.48, 3.00, 3.060, 8, 2.0, 2.0)
    # Engaged Carved-Stone South Wall Pilasters & Corbels at X = ±8.00 (catches Vault_End_South ribs cleanly -> ZERO floating wall rib ends!)
    for sx in (-8.0, 8.0):
        v35.add_box_uv(bm_wl, uv_wl, sx - 0.56, sx + 0.56, -0.05, 0.46, 3.00, 9.76, 1, 3.2, 2.4)
        for zc in (5.96, 9.62):
            v35.add_box_uv(bm_wl, uv_wl, sx - 0.64, sx + 0.64, -0.05, 0.54, zc, zc + 0.12, 2, 2.0, 2.0)
        for z0_c, z1_c, proj_c, hw_c, mc in [
            (9.00, 9.24, 0.58, 0.62, 1), (9.24, 9.52, 0.72, 0.70, 1),
            (9.52, 9.60, 0.76, 0.74, 8), (9.60, 9.86, 0.88, 0.80, 1), (9.86, 10.16, 0.68, 0.66, 1),
        ]:
            v35.add_box_uv(bm_wl, uv_wl, sx - hw_c, sx + hw_c, -0.05, proj_c, z0_c, z1_c, mc, 3.0, 2.4)
    v35.add_box_uv(bm_wl, uv_wl, -4.2,  4.2, -4.5,  0.0, 2.60, 3.00, 6, 4.0, 4.0, True)
    v35.add_box_uv(bm_wl, uv_wl, -4.2,  4.2, -4.5,  0.0, 9.20, 9.60, 0, 4.0, 2.4)
    v35.add_box_uv(bm_wl, uv_wl, -4.5, -3.4, -4.5, -1.0, 3.00, 9.20, 0, 4.0, 2.4)
    v35.add_box_uv(bm_wl, uv_wl,  3.4,  4.5, -4.5, -1.0, 3.00, 9.20, 0, 4.0, 2.4)
    v35.add_box_uv(bm_wl, uv_wl, -4.5,  4.5, -4.6, -4.2, 2.80, 9.60, 0, 4.0, 2.4)

    # North Apse Wall: Solid framed wall + glowing sapphire Rift Halo + 2-Step Carved Masonry Threshold under Great Gate!
    v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", 64.0, +1.0, -25.0, -8.0, 0.0, 14.00, 0.0, 0, 0, 0, 0, 1, 2)
    v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", 64.0, +1.0,   8.0, 25.0, 0.0, 14.00, 0.0, 0, 0, 0, 0, 1, 2)
    v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", 64.0, +1.0,  -8.0,  8.0, 0.0, 19.80,
                                  open_w=9.20, open_z0=1.20, open_z_spring=7.20, open_z_crown=13.00,
                                  mat_wall=0, mat_trim=1, mat_brass=2, n_seg=72, multi_order=False)
    v35.add_box_uv(bm_wl, uv_wl, -6.2, 6.2, 65.2, 66.2, 1.0, 15.0, 0, 4.0, 2.4)
    v35.add_pointed_arch_fill_panel(bm_wl, uv_wl, "Y", 64.92, 0.0, 9.10, 1.20, 7.20, 12.95, 5, n_seg=64, split_gap=0.0)
    # 2-Step Weathered Carved Stone & Dark-Marble Great Gate Threshold Masonry Steps (ZERO flat brass block wall!)
    v35.add_box_uv(bm_wl, uv_wl, -4.55, 4.55, 63.16, 64.95, 1.20, 1.46, 1, 2.8, 2.0)  # Lower carved stone step
    v35.add_box_uv(bm_wl, uv_wl, -4.56, 4.56, 63.14, 63.20, 1.43, 1.47, 8, 2.0, 2.0)  # Thin dark-bronze nosing lip
    v35.add_box_uv(bm_wl, uv_wl, -4.48, 4.48, 63.48, 64.95, 1.46, 1.72, 1, 2.8, 2.0)  # Upper carved stone sill step
    v35.add_box_uv(bm_wl, uv_wl, -4.48, 4.48, 63.48, 64.95, 1.72, 1.75, 7, 2.8, 2.8)  # Dark veined marble tread cap
    v35.add_box_uv(bm_wl, uv_wl, -4.50, 4.50, 63.46, 63.52, 1.70, 1.755, 8, 2.0, 2.0) # Crisp bronze nosing edge
    # Framing pilasters & string-courses cleanly OUTSIDE the ±5.70m Great Gate footprint (X = ±6.18m!)
    for xa, xb in [(-8.0, -5.78), (5.78, 8.0)]:
        for zc in (5.92, 13.45):
            v35.add_box_uv(bm_wl, uv_wl, xa, xb, 63.76, 64.02, zc, zc + 0.24, 1, 3.0, 2.4)
            v35.add_box_uv(bm_wl, uv_wl, xa, xb, 63.72, 64.02, zc + 0.22, zc + 0.28, 2, 2.0, 2.0)
            v35.add_box_uv(bm_wl, uv_wl, xa, xb, 63.74, 64.02, zc - 0.06, zc, 8, 2.0, 2.0)
    for sx in (-6.18, 6.18):
        v35.add_box_uv(bm_wl, uv_wl, sx - 0.24, sx + 0.24, 63.72, 64.02, 1.20, 13.50, 1, 3.0, 2.4)
        v35.add_box_uv(bm_wl, uv_wl, sx - 0.28, sx + 0.28, 63.68, 64.02, 7.12, 7.36, 2, 2.0, 2.0)

    Z_VAULT_SP = 9.76
    for sx in (-8.0, 8.0):
        wx_start, tx = sx - 0.13, 0.26
        for bay in range(8):
            y0, y1 = bay * 8.0, (bay + 1) * 8.0
            if bay in (1, 2, 5, 6, 7):
                v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", wx_start, tx, y0, y1, 3.30, 5.40,
                                              open_w=5.76, open_z0=3.30, open_z_spring=3.44, open_z_crown=5.14,
                                              mat_wall=0, mat_trim=1, mat_brass=2, n_seg=64, multi_order=True)
            if bay not in (3, 4):
                v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", wx_start, tx, y0, y1, Z_VAULT_SP, 20.00,
                                              open_w=8.00, open_z0=Z_VAULT_SP, open_z_spring=Z_VAULT_SP, open_z_crown=Z_VAULT_SP + 3.60,
                                              mat_wall=0, mat_trim=1, mat_brass=2, n_seg=56, multi_order=False)
        v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", wx_start, tx, 24.0, 40.0, Z_VAULT_SP, 24.00,
                                      open_w=16.00, open_z0=Z_VAULT_SP, open_z_spring=Z_VAULT_SP, open_z_crown=Z_VAULT_SP + 4.20,
                                      mat_wall=0, mat_trim=1, mat_brass=2, n_seg=64, multi_order=False)

    for sx in (-16.0, 16.0):
        for bay in range(8):
            y0, y1 = bay * 8.0, (bay + 1) * 8.0
            v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "X", sx - 0.12, 0.24, y0, y1, Z_VAULT_SP, Z_VAULT_SP + 3.95,
                                          open_w=8.00, open_z0=Z_VAULT_SP, open_z_spring=Z_VAULT_SP, open_z_crown=Z_VAULT_SP + 3.00,
                                          mat_wall=0, mat_trim=1, mat_brass=2, n_seg=56, multi_order=False)

    for wy in (24.0, 40.0):
        v35.add_pointed_arch_wall_bay(bm_wl, uv_wl, "Y", wy - 0.28, +0.56, -8.3, 8.3, 18.16, 24.00,
                                      open_w=16.0, open_z0=Z_VAULT_SP, open_z_spring=Z_VAULT_SP, open_z_crown=18.16,
                                      mat_wall=0, mat_trim=1, mat_brass=2, n_seg=64, multi_order=False)

    pier_arch_flags = {8.0: (False, True), 16.0: (True, True), 24.0: (True, False), 40.0: (False, True), 48.0: (True, True), 56.0: (True, True)}
    for sx in (-8.0, 8.0):
        for wy, tag, bw, r2f, _ in v36.MAIN_PIERS_Y:
            has_s, has_n = pier_arch_flags[wy]
            r_1f_shaft = 0.80 if tag == "PierA" else (0.67 if tag == "PierB" else 0.37)
            if tag in ("PierA", "PierB"):
                v37.add_wall_pier_respond_and_belt(bm_wl, uv_wl, sx, wy, r_1f_shaft, r2f, has_s, has_n, mat_stone=1, mat_wall=0, mat_brass=2, mat_bronze=8)
            else:
                for sgn_y, active in ((-1.0, has_s), (+1.0, has_n)):
                    if not active:
                        continue
                    y_in, y_out = wy + sgn_y * 0.30, wy + sgn_y * 1.12
                    v35.add_box_uv(bm_wl, uv_wl, sx - 0.22, sx + 0.22, min(y_in, y_out), max(y_in, y_out), 3.30, 5.40, 1, 3.2, 2.4)
                    y_c1 = wy + sgn_y * 1.14
                    v35.add_box_uv(bm_wl, uv_wl, sx - 0.28, sx + 0.28, min(y_in, y_c1), max(y_in, y_c1), 3.36, 3.44, 8, 2.0, 2.0)
                    v35.add_box_uv(bm_wl, uv_wl, sx - 0.26, sx + 0.26, min(y_in, y_c1), max(y_in, y_c1), 3.16, 3.36, 1, 3.0, 2.2)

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
        add_side_slab(16.74, 24.00,  8.0, 56.16)
        add_side_slab(16.74, 20.00, 56.16, 64.0)

        xe = 8.0 * side
        sgn_in = -1.0 if side > 0 else 1.0
        xc_lo, xc_hi = xe - 0.16, xe + 0.16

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

        nave_curb_holes = [
            (wy - (0.76 if tag == "PierA" else (0.64 if tag == "PierB" else 0.68)),
             wy + (0.76 if tag == "PierA" else (0.64 if tag == "PierB" else 0.68)))
            for wy, tag, _, _, _ in v36.MAIN_PIERS_Y
        ]
        for cy0, cy1 in v36.clear_intervals(0.0, 64.0, nave_curb_holes):
            v35.add_box_uv(bm_wl, uv_wl, xc_lo, xc_hi, cy0, cy1, 6.00, 6.14, 1, 4.0, 2.4)
            v35.add_box_uv(bm_wl, uv_wl, xc_lo + 0.02, xc_hi - 0.02, cy0, cy1, 6.14, 6.165, 2, 2.0, 2.0)

        # All 2F Nave Column & Wall Rail Anchor Sockets
        v38.add_rail_anchor_socket(bm_wl, uv_wl, xe,  0.00, 6.16, "Y", +1.0, mat_stone=1, mat_brass=2, mat_bronze=8)
        v38.add_rail_anchor_socket(bm_wl, uv_wl, xe, 64.00, 6.16, "Y", -1.0, mat_stone=1, mat_brass=2, mat_bronze=8)
        for wy, tag, _, _, _ in v36.MAIN_PIERS_Y:
            r_sh_actual = 0.822 if tag == "PierA" else (0.685 if tag == "PierB" else 0.370)
            v38.add_rail_anchor_socket(bm_wl, uv_wl, xe, wy - r_sh_actual, 6.16, "Y", -1.0, mat_stone=1, mat_brass=2, mat_bronze=8)
            v38.add_rail_anchor_socket(bm_wl, uv_wl, xe, wy + r_sh_actual, 6.16, "Y", +1.0, mat_stone=1, mat_brass=2, mat_bronze=8)

        for wy, tag, _, r2f, _ in v36.MAIN_PIERS_Y:
            wx = 8.0 * side
            if side > 0:
                v35.add_box_uv(bm_wl, uv_wl, 8.0, 9.20, wy - r2f, wy + r2f, 5.94, 6.00, 6, 4.0, 4.0, True)
            else:
                v35.add_box_uv(bm_wl, uv_wl, -9.20, -8.0, wy - r2f, wy + r2f, 5.94, 6.00, 6, 4.0, 4.0, True)
            r_sh_2f = 0.80 if tag == "PierA" else (0.67 if tag == "PierB" else 0.70)
            v37.add_grounding_octagonal_plinth(bm_wl, uv_wl, wx, wy, 6.00, r_sh_2f, mat_dark_marble=7, mat_stone=1, mat_brass=2, mat_bronze=8, is_2f=True)

        for wy in v36.PIER_D_Y:
            wx = 16.0 * side
            r = v36.PIER_D_R
            v35.add_box_uv(bm_wl, uv_wl, wx - r, wx + r, wy - r, wy + r, 5.94, 6.00, 6, 4.0, 4.0, True)
            v37.add_grounding_octagonal_plinth(bm_wl, uv_wl, wx, wy, 6.00, 0.70, mat_dark_marble=7, mat_stone=1, mat_brass=2, mat_bronze=8, is_2f=True)

        # 2F Stairwell Guardrail Curbs (Front South Wall Y=0..8 & Rear North Wall Y=56..64 + Top Return X=±19.86..±22.00 @Y=56.02!)
        for ax, y0, y1, wall_y, dir_w in [(20.86, 0.00, 7.98, 0.00, +1.0), (19.86, 56.02, 64.00, 64.00, -1.0)]:
            cx = ax * side
            v35.add_box_uv(bm_wl, uv_wl, cx - 0.14, cx + 0.14, y0, y1, 6.00, 6.14, 1, 4.0, 2.4)
            v35.add_box_uv(bm_wl, uv_wl, cx - 0.12, cx + 0.12, y0, y1, 6.14, 6.165, 2, 2.0, 2.0)
            v38.add_rail_anchor_socket(bm_wl, uv_wl, cx, wall_y, 6.16, "Y", dir_w, mat_stone=1, mat_brass=2, mat_bronze=8)
        # North U-Turn 2F top stairwell void return curb aligned cleanly @ Y=56.16 (X = ±19.72 .. ±22.18)
        xr0, xr1 = (19.72, 22.18) if side > 0 else (-22.18, -19.72)
        v35.add_box_uv(bm_wl, uv_wl, xr0, xr1, 56.00, 56.32, 6.00, 6.14, 1, 4.0, 2.4)
        v35.add_box_uv(bm_wl, uv_wl, xr0, xr1, 56.02, 56.30, 6.14, 6.165, 2, 2.0, 2.0)
        # North U-Turn 1F Mid-Landing North Wall Anchor Socket (X=±20.16, Y=64.00, Z=3.16)!
        v38.add_rail_anchor_socket(bm_wl, uv_wl, 20.16 * side, 64.00, 3.16, "Y", -1.0, mat_stone=1, mat_brass=2, mat_bronze=8)

        v38.add_1f_transept_coffered_transition_v38(bm_wl, uv_wl, side, mat_wall=0, mat_stone=1, mat_brass=2, mat_bronze=8)

    # USER IMAGE 1 FIX: Sculpted Weathered-Stone Impost + 4 Corner Gothic Broaches + 48-Seg Curved Crown on ALL 26 Columns!
    for wx in (-8.0, 8.0):
        for wy, tag, _, _, r_ab in v36.MAIN_PIERS_Y:
            add_sculpted_tas_de_charge_v39(bm_wl, uv_wl, wx, wy, z_abacus=9.58, r_abacus=r_ab,
                                           mat_stone=1, mat_brass=2, mat_bronze=8, mat_dark_marble=7, is_main_nave=True)
    for wx in (-16.0, 16.0):
        for wy in v36.PIER_D_Y:
            add_sculpted_tas_de_charge_v39(bm_wl, uv_wl, wx, wy, z_abacus=9.58, r_abacus=0.76,
                                           mat_stone=1, mat_brass=2, mat_bronze=8, mat_dark_marble=7, is_main_nave=False)

    bmesh.ops.recalc_face_normals(bm_wl, faces=bm_wl.faces)
    for f in bm_wl.faces:
        n = f.normal
        if max(abs(n.x), abs(n.y), abs(n.z)) < 0.996:
            f.smooth = True
    me_wl = bpy.data.meshes.new("SM_PM_Walls_And_Galleries_Mesh")
    bm_wl.to_mesh(me_wl)
    bm_wl.free()
    for m in (m_wall, m_trim_stone, m_brass, m_warm_port, m_cool_port, m_rift_glow, m_floor, m_plinth_marble, m_bronze):
        me_wl.materials.append(m)
    obj_wl = v35.link_obj(bpy.data.objects.new("SM_PM_Walls_And_Galleries", me_wl), c_walls)

    # ==========================================================================
    # D. 04_MAIN_SHELL_TRIPLE_DOMES (C1 Smooth Circular Oculus + Double Concentric Rings!)
    # ==========================================================================
    dome_mats = [m_vault, m_trim_stone, m_brass, m_oculus]
    me_dome_std    = v38.build_smooth_dome_16x16_mesh("SM_PM_Dome_Std16x16",  h_crown=9.60,  is_star_lantern=False, mats=dome_mats)
    me_dome_star   = v38.build_smooth_dome_16x16_mesh("SM_PM_Dome_Star16x16", h_crown=13.20, is_star_lantern=True,  mats=dome_mats)
    me_vault_end   = v38.build_smooth_groin_vault_mesh("SM_PM_Vault_End16x8", 16.0, 8.0, Z_VAULT_SP, 8.40, 0.44, 0.56, dome_mats, lift=0.14, add_roof_cap=True, inset_x=0.28, inset_y=0.36)
    me_side_1f     = v38.build_smooth_groin_vault_mesh("SM_PM_Vault_Side1F_8x8",   8.0, 8.0, 3.30, 1.92, 0.24, 0.28, dome_mats, lift=0.04, add_roof_cap=False, inset_x=0.24, inset_y=0.16)
    me_side_2f_i   = v38.build_smooth_groin_vault_mesh("SM_PM_Vault_Side2FIn_8x8", 8.0, 8.0, Z_VAULT_SP, 3.60, 0.30, 0.40, dome_mats, lift=0.14, add_roof_cap=True, inset_x=0.28, inset_y=0.18)
    me_side_2f_o   = v38.build_smooth_groin_vault_mesh("SM_PM_Vault_Side2FOut_8x8", 8.0, 8.0, Z_VAULT_SP, 3.00, 0.28, 0.38, dome_mats, lift=0.14, add_roof_cap=True, inset_x=0.26, inset_y=0.18)
    me_transept_2f = v38.build_smooth_groin_vault_mesh("SM_PM_Vault_Transept2F_8x16", 8.0, 16.0, Z_VAULT_SP, 4.20, 0.34, 0.44, dome_mats, lift=0.18, add_roof_cap=True, inset_x=0.28, inset_y=0.24)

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
            skip_1f = (bay == 0) or (bay == 7 and abs(cx) > 16.0) or (bay in (3, 4) and abs(cx) < 16.0)
            if not skip_1f:
                o1 = v35.link_obj(bpy.data.objects.new(f"Vault1F_{tag}_B{bay}", me_side_1f), c_domes)
                o1.location = Vector((cx, cy, 0.0))
            if not (bay in (3, 4) and abs(cx) < 16.0):
                o2 = v35.link_obj(bpy.data.objects.new(f"Vault2F_{tag}_B{bay}", me_2f), c_domes)
                o2.location = Vector((cx, cy, 0.0))

    # ==========================================================================
    # E. APPEND COMPLETE 16-PIECE MESHY KIT (BATCH 1 + BATCH 2 + 4-CHAIN CHANDELIER + 2F STAIR RAILS!)
    # ==========================================================================
    kit_names = [
        "SM_PM_Pier_Clustered_A", "SM_PM_Pier_Clustered_B", "SM_PM_Pier_Octagonal_CD",
        "SM_PM_Balustrade_Tile_167m", "SM_PM_Balustrade_EndPost", "SM_PM_Balustrade_PanelOnly_128m",
        "SM_PM_Balustrade_StairSlope_6m", "SM_PM_Balustrade_StairU_525m", "SM_PM_Balustrade_StairSouth_588m",
        "SM_PM_Balustrade_PitArc_58deg",
        "SM_PM_HeroChandelier_4Chain", "SM_PM_Chandelier_DropChain_1m",
        "SM_PM_PortalStoneArch", "SM_PM_GothicWallLantern", "SM_PM_NorthRiftSealGate",
    ]
    with bpy.data.libraries.load(str(KIT_BLEND), link=False) as (df, dt):
        dt.meshes = [m for m in df.meshes if any(m.startswith(k) for k in kit_names)]

    def get_kit_mesh(prefix: str) -> bpy.types.Mesh:
        for m in bpy.data.meshes:
            if m.name.startswith(prefix):
                return m
        raise RuntimeError(f"Missing kit mesh {prefix}")

    me_pier_a      = get_kit_mesh("SM_PM_Pier_Clustered_A")
    me_pier_b      = get_kit_mesh("SM_PM_Pier_Clustered_B")
    me_col_cd      = get_kit_mesh("SM_PM_Pier_Octagonal_CD")
    me_r_panel     = get_kit_mesh("SM_PM_Balustrade_PanelOnly_128m")
    me_r_tile      = get_kit_mesh("SM_PM_Balustrade_Tile_167m")
    me_r_post      = get_kit_mesh("SM_PM_Balustrade_EndPost")
    me_r_stair     = get_kit_mesh("SM_PM_Balustrade_StairSlope_6m")
    me_r_stair_u   = get_kit_mesh("SM_PM_Balustrade_StairU_525m")
    me_r_stair_s   = get_kit_mesh("SM_PM_Balustrade_StairSouth_588m")
    me_r_arc       = get_kit_mesh("SM_PM_Balustrade_PitArc_58deg")
    me_chandelier  = get_kit_mesh("SM_PM_HeroChandelier_4Chain")
    me_drop_chain  = get_kit_mesh("SM_PM_Chandelier_DropChain_1m")
    me_portal_arch = get_kit_mesh("SM_PM_PortalStoneArch")
    me_wall_lant   = get_kit_mesh("SM_PM_GothicWallLantern")
    me_north_gate  = get_kit_mesh("SM_PM_NorthRiftSealGate")

    # Apply Skill v3.1/v3.2 bottom capillary grounding to column & archway stonework
    for m_col in (me_pier_a.materials[0], me_col_cd.materials[0], me_portal_arch.materials[0]):
        v37.inject_capillary_grounding_on_meshy_mat(m_col, base_z0=0.05, height_m=0.52, darken=0.72)

    # 1) 26 Hero Meshy Columns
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

    # 2) ALL Zero-Gap Column-Anchored Balustrades + Exact-Slope 2F Staircase Handrails!
    nave_rail_holes = [
        (wy - (0.77 if tag == "PierA" else (0.63 if tag == "PierB" else 0.32)),
         wy + (0.77 if tag == "PierA" else (0.63 if tag == "PierB" else 0.32)))
        for wy, tag, _, _, _ in v36.MAIN_PIERS_Y
    ]
    nave_rail_spans = v36.clear_intervals(-0.05, 64.05, nave_rail_holes)

    for side in (-1.0, 1.0):
        stag = "E" if side > 0 else "W"
        rx = 8.00 * side
        for idx, (sy0, sy1) in enumerate(nave_rail_spans):
            v38.place_anchored_balustrade_run(c_rails, f"Rail_2FNave_{stag}_S{idx}",
                                              Vector((rx, sy0, 0.0)), Vector((rx, sy1, 0.0)), 6.16,
                                              me_r_panel, me_r_tile, me_r_post, start_post=False, end_post=False)
        v38.place_anchored_balustrade_run(c_rails, f"Rail_2FStairFront_{stag}",
                                          Vector((20.86 * side, -0.05, 0.0)), Vector((20.86 * side, 7.98, 0.0)), 6.16,
                                          me_r_panel, me_r_tile, me_r_post, start_post=False, end_post=True)
        v38.place_anchored_balustrade_run(c_rails, f"Rail_2FStairRear_{stag}",
                                          Vector((19.86 * side, 56.02, 0.0)), Vector((19.86 * side, 64.05, 0.0)), 6.16,
                                          me_r_panel, me_r_tile, me_r_post, start_post=True, end_post=False)
        # FIXED: 2F North U-Turn Top Stairwell Void Return Guardrail aligned @ Y=56.16 w/ solid EndPost right atop Upper Flight spine (X=±22.00)!
        v38.place_anchored_balustrade_run(c_rails, f"Rail_2FStairRearReturn_{stag}",
                                          Vector((19.96 * side, 56.16, 0.0)), Vector((22.16 * side, 56.16, 0.0)), 6.16,
                                          me_r_panel, me_r_tile, me_r_post, start_post=False, end_post=True)
        # NEW: 1F North U-Turn Mid-Landing Open-Edge Guardrail (X=±20.16, Y=61.41 -> 64.05 flush into North Wall!)
        v38.place_anchored_balustrade_run(c_rails, f"Rail_1FStairUMidLand_{stag}",
                                          Vector((20.16 * side, 61.41, 0.0)), Vector((20.16 * side, 64.05, 0.0)), 3.16,
                                          me_r_panel, me_r_tile, me_r_post, start_post=False, end_post=False)
        # NEW: North U-Turn Lower Flight Exact-Slope Balustrade (+0.5714, X=±20.16, Y=56.16 -> 61.41, Z=0.16 -> 3.16)
        o_ul = bpy.data.objects.new(f"Rail_StairU_Lower_{stag}", me_r_stair_u)
        o_ul.location = Vector((20.16 * side, 56.16, 0.16))
        o_ul.rotation_euler = Euler((0.0, 0.0, math.radians(90.0)), "XYZ")
        c_rails.objects.link(o_ul)
        # NEW: North U-Turn Upper Flight Spine Exact-Slope Balustrade (+0.5714 going South, X=±22.00, Y=61.41 -> 56.16, Z=3.16 -> 6.16)
        o_uu = bpy.data.objects.new(f"Rail_StairU_Upper_{stag}", me_r_stair_u)
        o_uu.location = Vector((22.00 * side, 61.41, 3.16))
        o_uu.rotation_euler = Euler((0.0, 0.0, math.radians(-90.0)), "XYZ")
        c_rails.objects.link(o_uu)
        # NEW: South Side 2F Staircase Exact-Slope Balustrade (+0.5102, X=±21.16, Y=2.00 -> 7.88, Z=3.16 -> 6.16)
        o_ss = bpy.data.objects.new(f"Rail_StairSouth2F_{stag}", me_r_stair_s)
        o_ss.location = Vector((21.16 * side, 2.00, 3.16))
        o_ss.rotation_euler = Euler((0.0, 0.0, math.radians(90.0)), "XYZ")
        c_rails.objects.link(o_ss)

        # Entry Terrace Continuous Zero-Gap Balustrades
        v38.place_anchored_balustrade_run(c_rails, f"Rail_TerraceSideDrop_{stag}",
                                          Vector((6.18 * side, 2.00, 0.0)), Vector((6.18 * side, 8.06, 0.0)), 3.155,
                                          me_r_panel, me_r_tile, me_r_post, start_post=True, end_post=True)
        v38.place_anchored_balustrade_run(c_rails, f"Rail_TerraceInner_{stag}",
                                          Vector((6.24 * side, 7.92, 0.0)), Vector((7.38 * side, 7.92, 0.0)), 3.155,
                                          me_r_panel, me_r_tile, me_r_post, start_post=False, end_post=False)
        v38.place_anchored_balustrade_run(c_rails, f"Rail_TerraceMid_{stag}",
                                          Vector((8.62 * side, 7.92, 0.0)), Vector((15.72 * side, 7.92, 0.0)), 3.155,
                                          me_r_panel, me_r_tile, me_r_post, start_post=False, end_post=False)
        v38.place_anchored_balustrade_run(c_rails, f"Rail_TerraceOut_{stag}",
                                          Vector((16.28 * side, 7.92, 0.0)), Vector((20.98 * side, 7.92, 0.0)), 3.155,
                                          me_r_panel, me_r_tile, me_r_post, start_post=False, end_post=True)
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
    # F. BATCH-2 MESHY 80K-QUAD HERO PROPS ASSEMBLY (CHANDELIERS + ARCHWAYS + GATE + WALL LANTERNS!)
    # ==========================================================================
    # 1) 3x 4-Chain Symmetric Crown Chandeliers hanging physically by forged-bronze DropChains from Dome Apexes!
    for cname, cy, z_hang, sc, z_apex in [
        ("HeroChandelier_01_DomeSouth", 16.0, 11.10, 1.00, 19.36),
        ("HeroChandelier_02_StarMain",  32.0, 14.10, 1.15, 22.96),
        ("HeroChandelier_03_DomeNorth", 48.0, 11.10, 1.00, 19.36),
    ]:
        oc = bpy.data.objects.new(cname, me_chandelier)
        oc.location = Vector((0.0, cy, z_hang))
        oc.scale = Vector((sc, sc, sc))
        c_hero2.objects.link(oc)
        # Connect top suspension ring (z_hang + 4.30*sc) seamlessly up into ceiling dome keystone medallion (z_apex)!
        z_ring_top = z_hang + 4.26 * sc
        n_seg_ch = max(1, int(math.ceil(z_apex - z_ring_top)))
        for ic in range(n_seg_ch):
            och = bpy.data.objects.new(f"{cname}_DropChain_{ic:02d}", me_drop_chain)
            och.location = Vector((0.0, cy, z_ring_top + ic * 0.98))
            och.scale = Vector((1.12 * sc, 1.12 * sc, 1.0))
            c_hero2.objects.link(och)

    # 2) 12x Hollow Carved Gothic Stone Portal Archways framing ALL 12 1F Side Alcoves 1:1!
    for side in (-1.0, 1.0):
        stag = "E" if side > 0 else "W"
        # Raw arch front faces -Y -> rotate +90deg for West wall (X=-24, face +X East) and -90deg for East wall (X=+24, face -X West)!
        rot_z = math.radians(90.0 if side < 0 else -90.0)
        for bay in range(1, 7):
            ym = bay * 8.0 + 4.0
            oa = bpy.data.objects.new(f"PortalStoneArch_1F_{stag}_B{bay}", me_portal_arch)
            oa.location = Vector((23.92 * side, ym, 0.0))
            oa.rotation_euler = Euler((0.0, 0.0, rot_z), "XYZ")
            c_hero2.objects.link(oa)

    # 2B) 1x Scaled Hero Meshy Stone Portal Archway framing the Grand South Arrival Entrance (Y=0.08, Z=3.00, facing +Y North!)
    oa_south = bpy.data.objects.new("PortalStoneArch_SouthGrandEntry", me_portal_arch)
    oa_south.location = Vector((0.0, 0.08, 3.00))
    oa_south.rotation_euler = Euler((0.0, 0.0, math.radians(180.0)), "XYZ")  # -Y front -> +Y facing into Sanctum!
    oa_south.scale = Vector((1.35, 1.00, 1.35))
    c_hero2.objects.link(oa_south)
    # Two Gothic Wall Lanterns flanking the South Grand Entrance Archway (facing +Y North into the Sanctum!)
    for sx in (-4.45, 4.45):
        ols = bpy.data.objects.new(f"WallLantern_SouthEntry_{'E' if sx > 0 else 'W'}", me_wall_lant)
        ols.location = Vector((sx, 0.02, 5.20))
        ols.rotation_euler = Euler((0.0, 0.0, math.radians(180.0)), "XYZ")
        c_hero2.objects.link(ols)

    # 3) 1x Monumental North Rift Sealed Great Gate (11.4 x 14.1m) seated squarely on North Apse Dais (Z=1.20m)!
    og = bpy.data.objects.new("Hero_NorthRiftSealGate_Main", me_north_gate)
    og.location = Vector((0.0, 64.15, 1.20))
    c_hero2.objects.link(og)

    # 4) 32x Gothic Wrought-Bronze Wall Lanterns mounted flush on 1F/2F Pilasters & Main Nave Piers!
    # Backplate lies at local Y=0, lantern projects toward -Y ->
    #   To face +X (mounted on West wall X=-23.58): rot_z = +90 deg (-Y -> +X)!
    #   To face -X (mounted on East wall X=+23.58): rot_z = -90 deg (-Y -> -X)!
    for side in (-1.0, 1.0):
        stag = "E" if side > 0 else "W"
        rot_in = math.radians(90.0 if side < 0 else -90.0)
        # 1F Outer Wall Pilasters (5 per side = 10 lanterns)
        for wy in (16.0, 24.0, 32.0, 40.0, 48.0):
            ol = bpy.data.objects.new(f"WallLantern_1FW_{stag}_Y{int(wy)}", me_wall_lant)
            ol.location = Vector((23.58 * side, wy, 2.35))
            ol.rotation_euler = Euler((0.0, 0.0, rot_in), "XYZ")
            c_hero2.objects.link(ol)
        # 2F Outer Wall Pilasters (7 per side = 14 lanterns)
        for wy in (8.0, 16.0, 24.0, 32.0, 40.0, 48.0, 56.0):
            ol = bpy.data.objects.new(f"WallLantern_2FW_{stag}_Y{int(wy)}", me_wall_lant)
            ol.location = Vector((23.58 * side, wy, 7.65))
            ol.rotation_euler = Euler((0.0, 0.0, rot_in), "XYZ")
            c_hero2.objects.link(ol)
        # 1F Hero Nave Piers (Pier A & Pier B facing inward into the grand Nave = 8 lanterns!)
        for wy, r_sh in [(8.0, 0.67), (24.0, 0.80), (40.0, 0.80), (56.0, 0.67)]:
            ol = bpy.data.objects.new(f"WallLantern_1FNave_{stag}_Y{int(wy)}", me_wall_lant)
            ol.location = Vector(((8.0 - r_sh) * side, wy, 2.65))
            ol.rotation_euler = Euler((0.0, 0.0, rot_in), "XYZ")
            c_hero2.objects.link(ol)

    # ==========================================================================
    # G. INSTALL REFINED GODSPACE COSMIC ASTROLABE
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
    # H. CINEMATIC CATHEDRAL LIGHTING ALIGNED TO REAL CHANDELIERS, WALL LANTERNS & RIFT GATE!
    # ==========================================================================
    # 4 Shadow-Casting Hero Lights aligned cleanly to the 3 hanging Crown Chandeliers + North Sealed Rift Gate!
    v35.add_point_light(c_lights, "Light_Shadow_01_Chandelier1", (0.0, 16.0, 12.6),  9200, (1.0, 0.74, 0.38), radius=1.5, cast_shadow=True).visible_glossy = False
    v35.add_point_light(c_lights, "Light_Shadow_02_StarChan2",   (0.0, 32.0, 16.0), 14500, (1.0, 0.78, 0.44), radius=1.8, cast_shadow=True).visible_glossy = False
    v35.add_point_light(c_lights, "Light_Shadow_03_Chandelier3", (0.0, 48.0, 12.6),  9200, (1.0, 0.74, 0.38), radius=1.5, cast_shadow=True).visible_glossy = False
    v35.add_point_light(c_lights, "Light_Shadow_04_RiftGate",    (0.0, 61.5,  7.5),  7800, (0.30, 0.68, 1.0), radius=1.5, cast_shadow=True).visible_glossy = False

    v35.add_point_light(c_lights, "Fill_AstrolabePit", (0.0, 32.0,  4.45), 4200, (0.34, 0.66, 1.0), radius=2.0, cast_shadow=False).visible_glossy = False
    v35.add_point_light(c_lights, "Fill_EntryStairs",  (0.0,  5.2,  6.20), 3200, (1.0, 0.76, 0.44), radius=1.2, cast_shadow=False).visible_glossy = False
    v35.add_point_light(c_lights, "Fill_Oculus_Dome2", (0.0, 32.0, 21.60), 3800, (1.0, 0.85, 0.56), radius=1.9, cast_shadow=False)

    # Sconce fill lights paired directly to the real mounted Gothic Wall Lanterns!
    for wy in (16.0, 24.0, 32.0, 40.0, 48.0):
        for nm, loc, eng, col in [
            (f"Sconce_1F_W_{int(wy)}", (-22.6, wy, 2.7), 1350, (1.0, 0.70, 0.34)),
            (f"Sconce_1F_E_{int(wy)}", ( 22.6, wy, 2.7), 1350, (0.48, 0.86, 0.76)),
            (f"Sconce_2F_W_{int(wy)}", (-22.6, wy, 8.0), 1550, (1.0, 0.74, 0.38)),
            (f"Sconce_2F_E_{int(wy)}", ( 22.6, wy, 8.0), 1550, (1.0, 0.74, 0.38)),
        ]:
            v35.add_point_light(c_lights, nm, loc, eng, col, radius=0.38, cast_shadow=False).visible_glossy = False
    for sx in (-22.0, 22.0):
        v35.add_point_light(c_lights, f"Sconce_StairS_{int(sx)}", (sx,  5.0, 7.6), 1600, (1.0, 0.76, 0.44), radius=0.45, cast_shadow=False).visible_glossy = False
        v35.add_point_light(c_lights, f"Sconce_StairN_{int(sx)}", (sx, 59.5, 4.8), 1800, (1.0, 0.76, 0.44), radius=0.55, cast_shadow=False).visible_glossy = False

    # ==========================================================================
    # I. SAVE V3.9 FULL HERO MASTER .BLEND & EXPORT REFRESHED UE5 ARCHITECTURE FBXS!
    # ==========================================================================
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"[SANCTUM-V39] Saved Full Hero Master Blend -> {OUT_BLEND}", flush=True)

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
        print(f"[SANCTUM-V39] Exported FBX -> {out_f.name} ({out_f.stat().st_size // 1024} KB)", flush=True)

    export_fbx_objects([obj_fl], "SM_PM_Floor_Main.fbx")
    export_fbx_objects([obj_st, obj_ucx], "SM_PM_Stairs_All.fbx")
    export_fbx_objects([obj_wl], "SM_PM_Walls_And_Galleries.fbx")

    # ==========================================================================
    # J. RENDER 8 HIGH-RES CYCLES OPTIX VERIFICATION SHOTS (COVERING EVERY V3.9 CHANGE!)
    # ==========================================================================
    cam_data = bpy.data.cameras.new("V39Cam")
    cam_data.clip_end = 300.0
    cam_obj = bpy.data.objects.new("V39Cam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.cycles.samples = 72

    # Render ONLY the 4 Doorway & Stairwell Audit Close-Ups + Grand Entry (fast OPTIX ~25s!)
    shots = [
        ("QA39_01_GrandEntry_FullHero",         (  0.0,  1.2, 4.65), (  0.0, 34.0,  7.40), 21.0),
        ("QA39_03_NorthRiftGreatGate_Hero",     (  0.0, 44.5, 5.20), (  0.0, 64.2,  7.40), 26.0),
        ("QA39_09_SouthEntrance_MeshyArch",     (  0.0, 12.8, 4.85), (  0.0,  0.0,  5.55), 22.0),
        ("QA39_10_NorthGate_StoneStepsMacro",   (  3.2, 59.5, 2.20), (  0.0, 64.1,  1.80), 32.0),
        ("QA39_11_1FPortalArch_MarbleSill",     (-19.8, 12.0, 0.90), (-23.9, 12.0,  0.60), 34.0),
        ("QA39_12_2F_NorthStairTop_SealedPost", (-17.0, 52.0, 7.60), (-21.8, 57.5,  6.60), 24.0),
    ]
    for sname, loc, tgt, lens in shots:
        cam_obj.location = Vector(loc)
        cam_data.lens = lens
        cam_obj.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        out_png = REV_DIR / f"{sname}.png"
        scene.render.filepath = str(out_png)
        bpy.ops.render.render(write_still=True)
        shutil.copy2(out_png, ART_DIR / f"{sname}.png")
        print(f"[SANCTUM-V39] Rendered {sname}", flush=True)

    print("SANCTUM_V39_FULL_HERO_ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
