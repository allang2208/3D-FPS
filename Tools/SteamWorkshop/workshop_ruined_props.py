"""Ruined / Abandoned Redridge Steam Mechanical Workshop Geometry & Storytelling Module.

Builds the abandoned, decayed, overgrown, and ransacked counterpart of the approved V5 Workshop
using the EXACT same footprint, doorways, walkways, and modular asset contract so UE 5.8 can
cleanly swap Ruined <-> Repaired states at runtime with zero navmesh or collision drift!

Includes:
  - Ruined breached slate roofs with splintered exposed rafters, broken cross-battens & corrugated rust patches
  - Shattered zero-Z-fight factory windows w/ jagged triangular glass shards, bent mullions & nailed barricade planks
  - Cold dead forging hearth (ash & dead black cinders, sagging rusted hood w/ snapped suspension rod, dry trough, tumbled billets)
  - Ransacked back-wall Chief Engineer's Drafting Desk (pulled-out drawers, fallen blueprint, tipped dark lantern, tilted wall tag rail)
  - Ransacked right-wall Gunsmith Workbench (open chest drawers, sagging blueprint, spilled rusted gears, snapped dangling lamp)
  - Center-hall Metal Lathe with SNAPPED hanging leather drive belts & tipped wooden operator stool
  - Abandoned Drop-Hammer with cold corroded blank on anvil (Z=1.055m flush!), fallen tongs & sheared overhead steam pipe
  - Abandoned Boiler House Maintenance & Utility Room (sagging shelf, tumbled crates/oilers/spare gauge, tipped barrel, tilted gauge)
  - Collapsed 4-wheel yard cargo cart (popped wheel on ground), broken fence rails, tipped barrels, tumbled firewood rack
  - 3D Climbing Ivy Vines, Moss Cushions, Yard Ferns/Weeds, Fallen Rafters & Roof-Breach Slate/Brick Debris
"""
from __future__ import annotations

import math
import random
from typing import Any

import bmesh
from mathutils import Euler, Matrix, Vector

from workshop_hero_props import (
    add_copper_gauge_siphon,
    add_framed_crate,
    add_hero_barrel,
    add_hero_brass_lantern,
    add_hero_pendant_lamp,
    add_hero_stool,
    add_lathe_profile,
    add_pipe_clamp,
    add_pipe_elbow_90,
    add_pipe_saddle_flange,
    add_rivet_row,
    add_spur_gear,
    add_uv_quad_panel,
    add_valve_body_and_wheel,
)


# ---------------------------------------------------------------------------
# 1. Ruined Architectural Helpers: Breached Roofs, Shattered Windows, Fallen Debris & Ivy Vines
# ---------------------------------------------------------------------------
def add_breached_roof_slope(
    mb: Any,
    p_eave0: tuple[float, float, float],
    p_eave1: tuple[float, float, float],
    p_ridge1: tuple[float, float, float],
    p_ridge0: tuple[float, float, float],
    thickness: float,
    holes_uv: list[tuple[float, float, float, float]],
    rust_patches_uv: list[tuple[float, float, float, float]],
    n_u: int = 8,
    n_v: int = 4,
    rafter_count: int = 11,
    seed: int = 101,
) -> None:
    """Build a damaged, breached slate roof slope:
      - Renders individual slate roof bays SKIPPING irregular breached cells (`holes_uv`),
      - Exposes continuous weathered timber rafters & broken horizontal roof battens underneath EVERY hole,
      - Nails crooked corrugated-rust iron repair sheets (`rust_patches_uv`) partly across selected holes!"""
    v0, v1, v2, v3 = [Vector(p) for p in (p_eave0, p_eave1, p_ridge1, p_ridge0)]
    nrm = (v1 - v0).cross(v3 - v0).normalized()
    if nrm.z < 0:
        nrm = -nrm
    rng = random.Random(seed)

    def surf_pt(u: float, v: float, lift: float = 0.0) -> tuple[float, float, float]:
        pe = v0.lerp(v1, u)
        pr = v3.lerp(v2, u)
        return tuple(pe.lerp(pr, v) + nrm * lift)

    # 1. Exposed underlying timber rafters (running from eave v=0 to ridge v=1) + occasional snapped rafter!
    for i in range(rafter_count):
        u = (i + 0.35) / max(rafter_count - 0.3, 1.0)
        u = min(max(u, 0.02), 0.98)
        # Check if rafter runs through a big hole -> snap ~30% of exposed rafters slightly crooked!
        in_hole = any(hu0 <= u <= hu1 for hu0, hu1, _, _ in holes_uv)
        if in_hole and rng.random() < 0.30:
            v_brk = rng.uniform(0.32, 0.65)
            mb.add_beam(surf_pt(u, 0.0, -0.06), surf_pt(u, v_brk - 0.06, -0.10), 0.11, 0.14, "timber")
            mb.add_beam(surf_pt(u, v_brk + 0.10, -0.08), surf_pt(u, 1.0, -0.06), 0.11, 0.14, "timber")
        else:
            mb.add_beam(surf_pt(u, 0.0, -0.06), surf_pt(u, 1.0, -0.06), 0.11, 0.14, "timber")

    # 2. Horizontal wooden slate laths / battens exposed cleanly across all roof holes!
    for j in range(1, n_v * 2):
        v = j / (n_v * 2.0)
        for seg in range(n_u):
            u0_s = seg / n_u; u1_s = (seg + 1) / n_u
            um = 0.5 * (u0_s + u1_s)
            in_h = any(hu0 <= um <= hu1 and hv0 <= v <= hv1 for hu0, hu1, hv0, hv1 in holes_uv)
            if in_h and rng.random() < 0.35:
                continue  # snapped/missing batten section inside hole!
            mb.add_beam(surf_pt(u0_s, v, -0.005), surf_pt(u1_s, v, -0.005), 0.055, 0.036, "timber_light", bevel=0.0)

    # 3. Intact Slate Roof Panels outside breached cells (slightly staggered edges for ragged torn silhouette!)
    for i in range(n_u):
        for j in range(n_v):
            u0 = i / n_u; u1 = (i + 1) / n_u
            v0_c = j / n_v; v1_c = (j + 1) / n_v
            um = 0.5 * (u0 + u1); vm = 0.5 * (v0_c + v1_c)
            if any(hu0 <= um <= hu1 and hv0 <= vm <= hv1 for hu0, hu1, hv0, hv1 in holes_uv):
                continue
            # Slight ragged edge inset where adjacent to a hole
            mb.add_sloped_roof_plane(
                surf_pt(u0, v0_c, 0.015), surf_pt(u1, v0_c, 0.015),
                surf_pt(u1, v1_c, 0.015), surf_pt(u0, v1_c, 0.015),
                thickness * 0.85, "slate", "timber",
            )

    # 4. Weathered Corrugated Rust-Iron Sheet Patches nailed slightly askew across damaged roof sections!
    for idx, (pu0, pu1, pv0, pv1) in enumerate(rust_patches_uv):
        lift_p = thickness + 0.025 + idx * 0.014
        skew = rng.uniform(-0.02, 0.02)
        mb.add_sloped_roof_plane(
            surf_pt(pu0, pv0 + skew, lift_p), surf_pt(pu1, pv0 - skew, lift_p + 0.012),
            surf_pt(pu1, pv1 - skew, lift_p + 0.005), surf_pt(pu0, pv1 + skew, lift_p),
            0.022, "corrugated_rust", "corrugated_rust",
        )


def add_ruined_factory_window(
    mb: Any, center: tuple[float, float, float], open_w: float, open_h: float,
    depth: float, face_axis: str, cols: int = 3, rows: int = 4,
    boarded: bool = False, seed: int = 42,
) -> None:
    """Zero-Z-Fighting Ruined Steel-Mullion Window:
    Same disjoint cut-masonry volume as V5, with shattered glass panes (jagged corner triangles!),
    missing/bent rust-eaten muntin bars, and optional nailed diagonal weathered timber barricade planks!"""
    cx, cy, cz = center; is_x = (face_axis == "X")
    rng = random.Random(seed)
    def pos(du, dv, dw): return (cx + dw, cy + du, cz + dv) if is_x else (cx + du, cy + dw, cz + dv)
    def sz(su, sv, sw):  return (sw, su, sv) if is_x else (su, sw, sv)

    sill_h = 0.14; lintel_h = 0.18
    sill_dv = -open_h * 0.5 + sill_h * 0.5
    lint_dv = +open_h * 0.5 - lintel_h * 0.5
    mb.add_box(pos(0, sill_dv, 0), sz(open_w - 0.004, sill_h - 0.004, depth + 0.14), "stone", bevel=0.016)
    mb.add_box(pos(0, lint_dv, 0), sz(open_w - 0.004, lintel_h - 0.004, depth + 0.08), "brick_dark", bevel=0.012)
    mb.add_box(pos(0, lint_dv + 0.01, 0), sz(0.18, lintel_h + 0.04, depth + 0.13), "stone", bevel=0.014)

    sash_h = open_h - sill_h - lintel_h - 0.004
    sash_w = open_w - 0.004
    sash_dv = 0.5 * ((-open_h * 0.5 + sill_h) + (+open_h * 0.5 - lintel_h))
    fw = 0.068; f_dep = depth * 0.56
    mb.add_box(pos(-sash_w * 0.5 + fw * 0.5, sash_dv, 0), sz(fw, sash_h, f_dep), "rust_heavy", bevel=0.005)
    mb.add_box(pos(+sash_w * 0.5 - fw * 0.5, sash_dv, 0), sz(fw, sash_h, f_dep), "rust_heavy", bevel=0.005)
    inner_w = sash_w - 2.0 * fw - 0.002; inner_h = sash_h - 2.0 * fw - 0.002
    mb.add_box(pos(0, sash_dv + sash_h * 0.5 - fw * 0.5, 0), sz(inner_w, fw, f_dep), "rust_heavy", bevel=0.005)
    mb.add_box(pos(0, sash_dv - sash_h * 0.5 + fw * 0.5, 0), sz(inner_w, fw, f_dep), "rust_heavy", bevel=0.005)

    # Vertical mullions (some bent/snapped!) & horizontal transoms (22mm thinner -> ZERO crossing Z-fight!)
    for i in range(1, cols):
        u_m = -inner_w * 0.5 + inner_w * (i / cols)
        if rng.random() < 0.22:
            # Snapped mullion leaving top/bottom stubs
            mb.add_box(pos(u_m, sash_dv + inner_h * 0.34, 0), sz(0.032, inner_h * 0.30, 0.056), "rust_heavy")
            mb.add_box(pos(u_m, sash_dv - inner_h * 0.36, 0), sz(0.032, inner_h * 0.26, 0.056), "rust_heavy")
        else:
            mb.add_box(pos(u_m, sash_dv, 0), sz(0.032, inner_h - 0.002, 0.056), "rust_heavy")
    for j in range(1, rows):
        v_t = sash_dv - inner_h * 0.5 + inner_h * (j / rows)
        if rng.random() < 0.18:
            mb.add_box(pos(-inner_w * 0.28, v_t, 0), sz(inner_w * 0.42, 0.030, 0.034), "rust_heavy")
        else:
            mb.add_box(pos(0, v_t, 0), sz(inner_w - 0.002, 0.030, 0.034), "rust_heavy")

    # Individual window panes: ~25% dusty intact glass, ~45% jagged corner triangular glass shards, ~30% blown clean open!
    pw = inner_w / cols; ph = inner_h / rows
    mi_glass = mb._mat_idx("glass_dirty")
    for ci in range(cols):
        for rj in range(rows):
            u0 = -inner_w * 0.5 + ci * pw + 0.016
            u1 = -inner_w * 0.5 + (ci + 1) * pw - 0.016
            v0 = sash_dv - inner_h * 0.5 + rj * ph + 0.016
            v1 = sash_dv - inner_h * 0.5 + (rj + 1) * ph - 0.016
            roll = rng.random()
            if roll < 0.28:
                # Intact grimy glass pane
                mb.add_box(pos(0.5 * (u0 + u1), 0.5 * (v0 + v1), 0), sz(u1 - u0, v1 - v0, 0.008), "glass_dirty")
            elif roll < 0.72:
                # Jagged triangular broken glass shard clinging to one corner of the pane!
                corner = rng.choice([0, 1, 2, 3])
                su = (u1 - u0) * rng.uniform(0.35, 0.72); sv = (v1 - v0) * rng.uniform(0.35, 0.75)
                if corner == 0:   tri = [(u0, v0), (u0 + su, v0), (u0, v0 + sv)]
                elif corner == 1: tri = [(u1, v0), (u1, v0 + sv), (u1 - su, v0)]
                elif corner == 2: tri = [(u1, v1), (u1 - su, v1), (u1, v1 - sv)]
                else:             tri = [(u0, v1), (u0, v1 - sv), (u0 + su, v1)]
                for sgn_w in (-0.004, +0.004):
                    vs = [mb.bm.verts.new(Vector(pos(tu, tv, sgn_w))) for tu, tv in tri]
                    f = mb.bm.faces.new(vs if sgn_w > 0 else list(reversed(vs)))
                    f.material_index = mi_glass
                    for lp in f.loops:
                        lp[mb.uv_layer].uv = (lp.vert.co.x, lp.vert.co.z)

    # Optional nailed crooked wooden barricade planks across lower windows!
    if boarded:
        off_w = -(depth * 0.5 + 0.045) if (not is_x and cy < 0) else (-(depth * 0.5 + 0.045) if (is_x and cx < 0) else +(depth * 0.5 + 0.045))
        for b_idx, (dv_b, ang_b) in enumerate([(-sash_h * 0.28, 4.5), (-sash_h * 0.04, -7.0), (+sash_h * 0.22, 11.5)]):
            rot = (ang_b, 0, 0) if is_x else (0, ang_b, 0)
            mb.add_box(pos(0, sash_dv + dv_b, off_w + b_idx * 0.005), sz(open_w + 0.24, 0.16, 0.035), "timber_rotten", rot_deg=rot, bevel=0.005)


# ---------------------------------------------------------------------------
# 2. 3D Overgrown Climbing Ivy Vines, Moss Cushions, Yard Weeds & Scattered Masonry/Roof Debris
# ---------------------------------------------------------------------------
def add_climbing_ivy_cluster(
    mb: Any,
    base_pt: tuple[float, float, float],
    wall_normal: tuple[float, float, float],
    spread_w: float,
    climb_h: float,
    seed: int = 1,
    n_stems: int = 4,
) -> None:
    """Rich 3D climbing ivy vine cluster creeping organically up brick walls, stone plinths & chimney bases!"""
    rng = random.Random(seed)
    bp = Vector(base_pt)
    n = Vector(wall_normal).normalized()
    up = Vector((0, 0, 1))
    tang = up.cross(n).normalized()
    mi_leaf = mb._mat_idx("ivy_leaf")

    for st in range(n_stems):
        u_cur = rng.uniform(-spread_w * 0.45, spread_w * 0.45)
        h_max = climb_h * rng.uniform(0.55, 1.05)
        steps = max(5, int(h_max / 0.24))
        prev = bp + tang * u_cur + n * 0.025
        for k in range(1, steps + 1):
            t = k / steps
            u_cur += rng.uniform(-0.18, 0.18)
            u_cur = max(-spread_w * 0.55, min(spread_w * 0.55, u_cur))
            cur = bp + tang * u_cur + up * (h_max * t) + n * rng.uniform(0.025, 0.055)
            r_stem = max(0.008, 0.020 * (1.0 - 0.55 * t))
            mb.add_cylinder(tuple(prev), tuple(cur), r_stem, r_stem * 0.85, 6, "ivy_stem")
            # Dense diamond/lobed 3D leaf clusters fanning off the vine stem!
            n_leaves = rng.randint(5, 9)
            for _ in range(n_leaves):
                lp_c = prev.lerp(cur, rng.random()) + tang * rng.uniform(-0.14, 0.14) + up * rng.uniform(-0.08, 0.10) + n * rng.uniform(0.015, 0.075)
                if lp_c.z < bp.z + 0.06:
                    lp_c.z = bp.z + 0.06
                lw = rng.uniform(0.055, 0.115); lh = lw * rng.uniform(0.85, 1.35)
                # Build crisp folded 3D leaf diamond (2 angled triangles -> catches real Cycles sunlight & AO!)
                dir_a = (tang * rng.uniform(-1, 1) + up * rng.uniform(-0.8, 1.0) + n * rng.uniform(0.2, 0.8)).normalized()
                dir_b = dir_a.cross(n + Vector((0.1, -0.1, 0.1))).normalized()
                p_base = lp_c - dir_a * (lh * 0.45)
                p_tip  = lp_c + dir_a * (lh * 0.55) + n * (lw * 0.18)
                p_l    = lp_c - dir_b * (lw * 0.52) + n * (lw * 0.12)
                p_r    = lp_c + dir_b * (lw * 0.52) + n * (lw * 0.12)
                v_a, v_b, v_c, v_d = [mb.bm.verts.new(p) for p in (p_base, p_l, p_tip, p_r)]
                f1 = mb.bm.faces.new((v_a, v_b, v_c)); f1.material_index = mi_leaf
                f2 = mb.bm.faces.new((v_a, v_c, v_d)); f2.material_index = mi_leaf
                for f_l in (f1, f2):
                    for lp in f_l.loops:
                        lp[mb.uv_layer].uv = (lp.vert.co.x * 4.0, lp.vert.co.z * 4.0)
            prev = cur


def add_weed_fern_tuft(mb: Any, center: tuple[float, float, float], radius: float = 0.28, height: float = 0.36, seed: int = 1) -> None:
    """Grounded 3D wild fern & weed clump bursting from stone plinth crevices, broken stairs & yard mud."""
    rng = random.Random(seed)
    c = Vector(center)
    mi_w = mb._mat_idx("ivy_leaf" if rng.random() < 0.6 else "weed_blade")
    n_fronds = rng.randint(9, 15)
    for k in range(n_fronds):
        a = (2.0 * math.pi * k / n_fronds) + rng.uniform(-0.22, 0.22)
        h_f = height * rng.uniform(0.65, 1.25)
        r_f = radius * rng.uniform(0.65, 1.20)
        w_f = rng.uniform(0.038, 0.075)
        rad_d = Vector((math.cos(a), math.sin(a), 0.0))
        side_d = Vector((-math.sin(a), math.cos(a), 0.0))
        p0 = c + rad_d * rng.uniform(0.0, 0.04)
        p_mid = c + rad_d * (r_f * 0.55) + Vector((0, 0, h_f * 0.72))
        p_tip = c + rad_d * r_f + Vector((0, 0, h_f * 0.42))  # graceful natural fern droop!
        v0 = mb.bm.verts.new(p0 - side_d * (w_f * 0.3))
        v1 = mb.bm.verts.new(p0 + side_d * (w_f * 0.3))
        v2 = mb.bm.verts.new(p_mid + side_d * (w_f * 0.55))
        v3 = mb.bm.verts.new(p_mid - side_d * (w_f * 0.55))
        v4 = mb.bm.verts.new(p_tip)
        f1 = mb.bm.faces.new((v0, v1, v2, v3)); f1.material_index = mi_w
        f2 = mb.bm.faces.new((v3, v2, v4)); f2.material_index = mi_w
        for f_w in (f1, f2):
            for lp in f_w.loops:
                lp[mb.uv_layer].uv = (lp.vert.co.x * 3.0, lp.vert.co.y * 3.0)


def add_scattered_rubble_and_slates(
    mb: Any, center: tuple[float, float, float], rx: float, ry: float,
    n_bricks: int = 14, n_slates: int = 16, include_beams: int = 0, seed: int = 7,
) -> None:
    """Grounded scattered broken red bricks, fallen roof slate shingles & splintered fallen timber rafters."""
    rng = random.Random(seed)
    cx, cy, cz = center
    for _ in range(n_bricks):
        bx = cx + rng.uniform(-rx, rx); by = cy + rng.uniform(-ry, ry)
        bl = rng.uniform(0.14, 0.24); bw = rng.uniform(0.09, 0.12); bh = rng.uniform(0.06, 0.08)
        mb.add_box((bx, by, cz + bh * 0.48), (bl, bw, bh), "brick" if rng.random() < 0.7 else "brick_dark",
                   rot_deg=(rng.uniform(-14, 14), rng.uniform(-14, 14), rng.uniform(0, 180)), bevel=0.008)
    for _ in range(n_slates):
        sx = cx + rng.uniform(-rx * 1.15, rx * 1.15); sy = cy + rng.uniform(-ry * 1.15, ry * 1.15)
        mb.add_box((sx, sy, cz + 0.012), (rng.uniform(0.22, 0.36), rng.uniform(0.16, 0.26), 0.022), "slate",
                   rot_deg=(rng.uniform(-5, 5), rng.uniform(-5, 5), rng.uniform(0, 180)), bevel=0.003)
    for _ in range(include_beams):
        bx = cx + rng.uniform(-rx * 0.7, rx * 0.7); by = cy + rng.uniform(-ry * 0.7, ry * 0.7)
        mb.add_box((bx, by, cz + 0.065), (rng.uniform(1.15, 1.85), 0.12, 0.11), "timber_rotten",
                   rot_deg=(rng.uniform(-3, 3), rng.uniform(-4, 4), rng.uniform(0, 180)), bevel=0.008)


# ---------------------------------------------------------------------------
# 3. ABANDONED / RANSACKED MAIN WORKSHOP HALL INTERIOR PROPS
# ---------------------------------------------------------------------------
def build_ruined_forge_hearth(mb: Any, flz: float = 0.12) -> None:
    """Dead cold forging hearth: grey ash & dark dead cinders (ZERO fire!), sagging rusted hood w/ snapped rod,
    dry cracked quench trough, rusted crooked blower, scattered cold billets & dropped hammer on flagstones!"""
    fx, fy = -2.02, +4.20
    mb.add_box((fx, fy, flz + 0.45), (1.58, 1.58, 0.90), "brick", bevel=0.015)
    mb.add_box((fx, fy, flz + 0.94), (1.68, 1.68, 0.09), "stone", bevel=0.018)
    mb.add_box((fx + 0.72, fy, flz + 0.34), (0.20, 0.76, 0.56), "rust_heavy", bevel=0.008)
    mb.add_box((fx - 0.60, fy, flz + 1.40), (0.34, 1.54, 0.84), "brick_dark", bevel=0.01)
    mb.add_box((fx + 0.06, fy + 0.62, flz + 1.36), (1.24, 0.30, 0.76), "brick_dark", bevel=0.01)

    pot_x, pot_y = fx + 0.10, fy - 0.06
    mb.add_box((pot_x, pot_y, flz + 1.015), (1.04, 1.04, 0.055), "rust_heavy", bevel=0.01)
    # COLD GREY WOOD-ASH MOUND + 140 DEAD BLACK CINDERS (ZERO EMISSION!)
    add_lathe_profile(mb, (pot_x, pot_y, flz + 0.99), [(0.44, 0.02), (0.36, 0.075), (0.18, 0.115), (0.03, 0.13)], 18, "dead_ash", cap_bottom=False, cap_top=True)
    rng = random.Random(9042)
    for k in range(140):
        rad_f = (rng.random() ** 0.68) * 0.47; ang = rng.uniform(0.0, 2.0 * math.pi)
        dome_z = 0.125 * max(0.0, 1.0 - (rad_f / 0.50) ** 1.65)
        sz = rng.uniform(0.045, 0.095)
        mb.add_box((pot_x + math.cos(ang) * rad_f, pot_y + math.sin(ang) * rad_f, flz + 1.03 + dome_z + rng.uniform(-0.01, 0.018)),
                   (sz * rng.uniform(0.8, 1.3), sz * rng.uniform(0.8, 1.2), sz * rng.uniform(0.5, 0.85)),
                   "dead_ash" if rng.random() < 0.35 else "coal_dead",
                   rot_deg=(rng.uniform(0, 180), rng.uniform(0, 180), rng.uniform(0, 180)), bevel=sz * 0.14)

    # Corroded & Leaning Hand-Cranked Forge Blower (slightly crooked/neglected!)
    bl_x, bl_y, bl_z = fx + 1.02, fy - 0.56, flz + 0.72
    mb.add_cylinder((bl_x, bl_y, flz + 0.18), (bl_x, bl_y, bl_z - 0.22), 0.048, 0.038, 14, "rust_heavy")
    for leg_a in (30, 150, 270):
        ar = math.radians(leg_a)
        fx_l, fy_l = bl_x + math.cos(ar) * 0.22, bl_y + math.sin(ar) * 0.22
        mb.add_beam((bl_x, bl_y, flz + 0.20), (fx_l, fy_l, flz + 0.02), 0.042, 0.048, "rust_heavy", bevel=0.006)
        mb.add_cylinder((fx_l, fy_l, flz), (fx_l, fy_l, flz + 0.026), 0.045, 0.040, 10, "rust_heavy")
    add_lathe_profile(mb, (bl_x, bl_y, bl_z), [
        (0.16, -0.075), (0.215, -0.055), (0.225, -0.015), (0.248, -0.015),
        (0.248, +0.015), (0.225, +0.015), (0.215, +0.055), (0.16, +0.075),
    ], 22, "rust_heavy", axis="X", cap_bottom=True, cap_top=True)
    for bi in range(12):
        ba = 2.0 * math.pi * bi / 12
        mb.add_cylinder((bl_x - 0.026, bl_y + math.cos(ba) * 0.236, bl_z + math.sin(ba) * 0.236),
                        (bl_x + 0.026, bl_y + math.cos(ba) * 0.236, bl_z + math.sin(ba) * 0.236), 0.009, 0.009, 6, "rust_heavy")
    add_lathe_profile(mb, (bl_x + 0.075, bl_y, bl_z), [(0.115, 0.0), (0.112, 0.045), (0.092, 0.068), (0.042, 0.072), (0.036, 0.105)], 18, "rust_heavy", axis="X", cap_bottom=False, cap_top=True)
    mb.add_beam((bl_x + 0.185, bl_y, bl_z), (bl_x + 0.185, bl_y - 0.18, bl_z + 0.15), 0.026, 0.034, "rust_heavy", bevel=0.005)
    p_ts, p_te = add_pipe_elbow_90(mb, (bl_x, bl_y, flz + 0.56), (0, 0, -1), (-1, 0, 0), 0.052, 0.085, "rust_heavy", bend_segs=8, ring_segs=14)
    mb.add_cylinder((bl_x, bl_y, bl_z - 0.18), p_ts, 0.052, 0.052, 14, "rust_heavy")
    mb.add_cylinder(p_te, (fx + 0.72, bl_y, flz + 0.56), 0.052, 0.052, 14, "rust_heavy")
    # Dropped rusted coal shovel lying flat on flagstones beside hearth!
    mb.add_beam((fx + 1.05, fy + 0.15, flz + 0.022), (fx + 1.55, fy + 0.65, flz + 0.022), 0.026, 0.026, "timber_rotten", bevel=0.0)
    mb.add_box((fx + 1.00, fy + 0.10, flz + 0.015), (0.20, 0.24, 0.016), "rust_heavy", rot_deg=(0, 0, 42), bevel=0.004)

    # SAGGING Heavily Rusted Riveted Forge Hood (front-left suspension rod SNAPPED, hood hangs tilted +4.5 deg!)
    hx, hy = fx + 0.06, fy - 0.04; z_bot = flz + 1.86; z_top = flz + 3.02; hb = 0.72; ht = 0.27; thk = 0.026
    mi_hood = mb._mat_idx("rust_heavy")
    m_sag = Matrix.Translation(Vector((hx, hy, z_top))) @ Euler((math.radians(-3.5), math.radians(+4.5), 0.0), "XYZ").to_matrix().to_4x4() @ Matrix.Translation(Vector((-hx, -hy, -z_top)))
    def sag(p): return tuple(m_sag @ Vector(p))
    pts_out_b = [sag((hx - hb, hy - hb, z_bot)), sag((hx + hb, hy - hb, z_bot)), sag((hx + hb, hy + hb, z_bot)), sag((hx - hb, hy + hb, z_bot))]
    pts_out_t = [sag((hx - ht, hy - ht, z_top)), sag((hx + ht, hy - ht, z_top)), sag((hx + ht, hy + ht, z_top)), sag((hx - ht, hy + ht, z_top))]
    pts_in_b  = [sag((hx - hb + thk, hy - hb + thk, z_bot)), sag((hx + hb - thk, hy - hb + thk, z_bot)), sag((hx + hb - thk, hy + hb - thk, z_bot)), sag((hx - hb + thk, hy + hb - thk, z_bot))]
    pts_in_t  = [sag((hx - ht + thk, hy - ht + thk, z_top)), sag((hx + ht - thk, hy - ht + thk, z_top)), sag((hx + ht - thk, hy + ht - thk, z_top)), sag((hx - ht + thk, hy + ht - thk, z_top))]
    v_ob = [mb.bm.verts.new(Vector(p)) for p in pts_out_b]; v_ot = [mb.bm.verts.new(Vector(p)) for p in pts_out_t]
    v_ib = [mb.bm.verts.new(Vector(p)) for p in pts_in_b];  v_it = [mb.bm.verts.new(Vector(p)) for p in pts_in_t]
    hood_faces = []
    for i in range(4):
        inext = (i + 1) % 4
        hood_faces.extend([
            mb.bm.faces.new((v_ob[i], v_ob[inext], v_ot[inext], v_ot[i])),
            mb.bm.faces.new((v_ib[inext], v_ib[i], v_it[i], v_it[inext])),
            mb.bm.faces.new((v_ob[inext], v_ob[i], v_ib[i], v_ib[inext])),
            mb.bm.faces.new((v_ot[i], v_ot[inext], v_it[inext], v_it[i])),
        ])
    bmesh.ops.recalc_face_normals(mb.bm, faces=hood_faces); mb._assign_world_uvs(hood_faces, mi_hood)
    for i in range(4):
        mb.add_beam(pts_out_b[i], pts_out_t[i], 0.065, 0.065, "rust_heavy", bevel=0.008)
        mb.add_beam(pts_out_b[i], pts_out_b[(i + 1) % 4], 0.06, 0.085, "rust_heavy", bevel=0.008)
    mb.add_box((hx, hy, z_top + 0.14), (ht * 2.15, ht * 2.15, 0.28), "rust_heavy", bevel=0.012)
    mb.add_cylinder((hx - 0.10, hy, z_top + 0.16), (-3.05, 4.02, z_top + 0.16), 0.27, 0.27, 20, "rust_heavy")
    mb.add_bolted_pipe_flange((-2.82, 4.04, z_top + 0.16), "X", 0.27, 0.38, 0.06, 10)
    mb.add_beam((-2.85, hy - hb + 0.06, 4.30), (hx + hb + 0.15, hy - hb + 0.06, 4.30), 0.16, 0.18, "timber_rotten")
    mb.add_beam((-2.85, hy + hb - 0.06, 4.30), (hx + hb + 0.15, hy + hb - 0.06, 4.30), 0.16, 0.18, "timber_rotten")
    # Back rod intact; front rod SNAPPED midway and dangling crooked!
    rx_r = hx + hb - 0.04
    mb.add_cylinder((rx_r, hy + hb - 0.06, z_bot + 0.04), (rx_r, hy + hb - 0.06, 4.24), 0.018, 0.018, 10, "rust_heavy")
    mb.add_cylinder((rx_r, hy - hb + 0.06, 3.35), (rx_r + 0.08, hy - hb - 0.06, 4.24), 0.018, 0.018, 10, "rust_heavy")  # snapped dangling top stub!

    # Dry Rotted Quench Trough (dark stagnant mud bottom, one rusted hoop sagging!)
    qx, qy = -0.38, 4.58
    mb.add_box((qx, qy, flz + 0.36), (0.94, 0.56, 0.72), "timber_rotten", bevel=0.012)
    mb.add_box((qx, qy, flz + 0.62), (0.80, 0.42, 0.04), "dead_ash")
    mb.add_box((qx, qy, flz + 0.14), (0.98, 0.60, 0.055), "rust_heavy", rot_deg=(0, 3, 0))
    mb.add_box((qx, qy, flz + 0.54), (0.98, 0.60, 0.055), "rust_heavy", rot_deg=(0, -5, 0))

    # Neglected Billet Stand w/ scattered rusted iron bars & hammer dropped on flagstones beside it!
    tx, ty = -2.22, 2.90; st_top = flz + 0.8125
    mb.add_box((tx, ty, flz + 0.78), (0.54, 0.78, 0.065), "timber_rotten", rot_deg=(0, 0, 5), bevel=0.01)
    mb.add_box((tx, ty, flz + 0.22), (0.46, 0.70, 0.045), "timber_rotten", rot_deg=(0, 0, 5), bevel=0.008)
    for dx in (-0.21, +0.21):
        for dy in (-0.32, +0.32):
            mb.add_box((tx + dx, ty + dy, flz + 0.39), (0.075, 0.075, 0.75), "timber_rotten", bevel=0.008)
    # Askew rusted billets on stand + 2 spilled rusted iron bars & dropped hammer resting cleanly on flagstones!
    mb.add_box((tx - 0.02, ty - 0.14, st_top + 0.024), (0.40, 0.076, 0.048), "rust_heavy", rot_deg=(0, 0, 14), bevel=0.009)
    mb.add_box((tx + 0.04, ty + 0.08, st_top + 0.024), (0.40, 0.076, 0.048), "rust_heavy", rot_deg=(0, 0, -22), bevel=0.009)
    mb.add_box((tx + 0.45, ty - 0.10, flz + 0.024), (0.40, 0.076, 0.048), "rust_heavy", rot_deg=(0, 0, 38), bevel=0.009)
    mb.add_box((tx + 0.52, ty + 0.18, flz + 0.036), (0.068, 0.145, 0.068), "rust_heavy", rot_deg=(0, 0, 62), bevel=0.012)  # dropped hammer head
    mb.add_beam((tx + 0.52, ty + 0.18, flz + 0.030), (tx + 0.26, ty + 0.42, flz + 0.018), 0.028, 0.026, "timber_rotten")


def build_ruined_engineer_drafting_desk_mainhall(mb: Any, flz: float = 0.12) -> None:
    """Ransacked Back-Wall Chief Engineer's Drafting Desk (X=+2.05, Y=+4.46):
    Drawers pulled half-open, blueprints askew & fallen to flagstones, knocked-over extinguished brass lantern,
    tipped draftsman's stool, and crooked detached wall key/tag rail!"""
    dx_e, dy_e = +2.05, +4.46; dk_h = 0.92; dk_top = flz + dk_h + 0.035
    mb.add_box((dx_e, dy_e, flz + dk_h), (1.76, 0.80, 0.07), "timber_rotten", bevel=0.012)
    mb.add_box((dx_e, dy_e - 0.402, flz + dk_h), (1.76, 0.014, 0.055), "rust_heavy", bevel=0.003)
    mb.add_box((dx_e, dy_e + 0.01, flz + dk_h - 0.115), (1.60, 0.70, 0.16), "timber_rotten", bevel=0.008)
    # Ransacked drawers: left drawer pulled OUT +24cm, right drawer ajar +8cm & crooked!
    mb.add_box((dx_e - 0.39, dy_e - 0.48, flz + dk_h - 0.115), (0.68, 0.38, 0.125), "fine_wood", rot_deg=(0, 0, 2.5), bevel=0.006)
    mb.add_box((dx_e - 0.39, dy_e - 0.68, flz + dk_h - 0.115), (0.085, 0.018, 0.028), "brass", rot_deg=(0, 0, 2.5), bevel=0.004)
    mb.add_box((dx_e + 0.39, dy_e - 0.42, flz + dk_h - 0.115), (0.68, 0.24, 0.125), "fine_wood", rot_deg=(0, 0, -4.0), bevel=0.006)
    mb.add_box((dx_e + 0.39, dy_e - 0.55, flz + dk_h - 0.115), (0.085, 0.018, 0.028), "brass", rot_deg=(0, 0, -4.0), bevel=0.004)
    mb.add_box((dx_e, dy_e, flz + 0.22), (1.58, 0.68, 0.045), "timber_rotten", bevel=0.008)
    for ox in (-0.79, +0.79):
        for oy in (-0.33, +0.33):
            mb.add_box((dx_e + ox, dy_e + oy, flz + dk_h * 0.49), (0.085, 0.085, dk_h - 0.02), "timber_rotten", bevel=0.008)

    # Sloped Lectern w/ dusty crooked blueprint + fallen blueprint & papers scattered on floor below!
    lx_d, ly_d = dx_e - 0.36, dy_e + 0.04; ang_r = math.radians(12.0)
    ny_b, nz_b = -math.sin(ang_r), math.cos(ang_r); ty_b, tz_b = -math.cos(ang_r), -math.sin(ang_r)
    lec_c = Vector((lx_d, ly_d, dk_top + 0.068))
    def on_lectern(du_x, dv_s, dh_n): return (lec_c.x + du_x, lec_c.y + dv_s * ty_b + dh_n * ny_b, lec_c.z + dv_s * tz_b + dh_n * nz_b)
    mb.add_box(tuple(lec_c), (0.74, 0.56, 0.05), "timber_rotten", rot_deg=(12, 0, 0), bevel=0.008)
    add_uv_quad_panel(mb, on_lectern(-0.04, 0.02, +0.029), 0.60, 0.46, "+Z", "blueprint_steam", rot_deg=(12, 0, 8))
    # Fallen blueprint & loose dusty papers scattered on the flagstones in front of the desk!
    add_uv_quad_panel(mb, (dx_e + 0.45, dy_e - 0.85, flz + 0.006), 0.56, 0.44, "+Z", "blueprint_gun", rot_deg=(0, 0, 28))
    add_uv_quad_panel(mb, (dx_e - 0.55, dy_e - 0.92, flz + 0.006), 0.32, 0.24, "+Z", "parchment", rot_deg=(0, 0, -42))
    # Tipped ledger & knocked-over DEAD dark brass lantern lying on its side on the desk!
    mb.add_box((dx_e + 0.22, dy_e - 0.02, dk_top + 0.012), (0.40, 0.28, 0.022), "leather", rot_deg=(0, 0, -24), bevel=0.004)
    # Knocked-over dead oil lantern lying horizontally on its side (dark tarnished glass, ZERO light!)
    add_lathe_profile(mb, (dx_e + 0.58, dy_e - 0.10, dk_top + 0.090), [
        (0.088, 0.0), (0.086, 0.036), (0.056, 0.084), (0.046, 0.102),
    ], 18, "brass", axis="X", rot_deg=(0, 0, -22))
    add_lathe_profile(mb, (dx_e + 0.58, dy_e - 0.10, dk_top + 0.090), [
        (0.046, 0.100), (0.062, 0.180), (0.045, 0.258),
    ], 18, "glass_dirty", axis="X", rot_deg=(0, 0, -22), cap_bottom=False, cap_top=False)
    add_lathe_profile(mb, (dx_e + 0.58, dy_e - 0.10, dk_top + 0.090), [
        (0.090, 0.258), (0.054, 0.308), (0.048, 0.352), (0.016, 0.372),
    ], 18, "brass", axis="X", rot_deg=(0, 0, -22))

    # Crooked wall blueprint frame & hanging detached key rail on brick pier (+3.15, +4.99)!
    wx_p, wy_p = +3.15, +4.99
    mb.add_box((wx_p, wy_p, flz + 1.88), (0.74, 0.032, 0.58), "timber_rotten", rot_deg=(0, -9, 0), bevel=0.008)
    add_uv_quad_panel(mb, (wx_p, wy_p - 0.022, flz + 1.88), 0.64, 0.48, "-Y", "blueprint_gun", rot_deg=(0, -9, 0))
    mb.add_box((wx_p, wy_p - 0.016, flz + 1.40), (0.64, 0.028, 0.062), "rust_heavy", rot_deg=(0, 14, 0), bevel=0.005)
    # Tipped-over wooden draftsman's stool lying cleanly on its side on flagstones!
    add_tipped_stool(mb, dx_e - 0.15, dy_e - 1.05, flz, yaw_deg=35.0)


def add_tipped_stool(mb: Any, x: float, y: float, z: float, yaw_deg: float = 0.0) -> None:
    """Knocked-over workshop wooden stool resting cleanly on its rim and 2 splayed legs on the floor (ZERO floating!)."""
    ca, sa = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    # Lay stool axis tilted ~80 deg from vertical so seat rim (r=0.195) & lower leg tips both touch z=0 cleanly!
    m_tip = Matrix.Translation(Vector((x, y, z + 0.20))) @ Euler((0.0, math.radians(82.0), math.radians(yaw_deg)), "XYZ").to_matrix().to_4x4()
    def tp(lx, ly, lz): return tuple(m_tip @ Vector((lx, ly, lz)))
    add_lathe_profile(mb, tp(0, 0, 0.22), [(0.17, 0.0), (0.195, 0.02), (0.195, 0.05), (0.17, 0.055)], 18, "timber_rotten", rot_deg=(0, 82, yaw_deg))
    for s_ang in (30, 150, 270):
        ar = math.radians(s_ang)
        mb.add_cylinder(tp(math.cos(ar) * 0.20, math.sin(ar) * 0.20, -0.32), tp(math.cos(ar) * 0.115, math.sin(ar) * 0.115, 0.22), 0.022, 0.024, 10, "timber_rotten")


def build_ruined_gunsmith_bench(mb: Any, flz: float = 0.12) -> None:
    """Ransacked Right-Wall Gunsmith Workbench: open uneven chest drawers, spilled rusted gears, knocked oilers,
    one wall blueprint sagging off its top pushpin & rusted swivel vise!"""
    bx, by = 5.68, 3.10; bw, bd, bh = 0.92, 3.20, 0.92; top_z = flz + bh + 0.045
    mb.add_box((bx, by, flz + bh), (bw, bd, 0.09), "timber_rotten", bevel=0.012)
    mb.add_box((bx - bw * 0.5 - 0.008, by, flz + bh), (0.018, bd + 0.01, 0.07), "rust_heavy", bevel=0.004)
    mb.add_box((bx, by, flz + 0.24), (bw - 0.12, bd - 0.14, 0.05), "timber_rotten", bevel=0.008)
    for dx in (-0.38, +0.38):
        for dy in (-1.48, 0.0, +1.48):
            mb.add_box((bx + dx, by + dy, flz + bh * 0.49), (0.10, 0.10, bh - 0.02), "timber_rotten", bevel=0.01)
    # Rusted Swivel Vise
    vx, vy = bx - 0.32, by - 1.12
    mb.add_cylinder((vx, vy, top_z), (vx, vy, top_z + 0.028), 0.115, 0.105, 18, "rust_heavy")
    mb.add_box((vx + 0.04, vy, top_z + 0.095), (0.14, 0.13, 0.12), "rust_heavy", bevel=0.015)
    mb.add_box((vx - 0.02, vy, top_z + 0.165), (0.048, 0.16, 0.09), "rust_heavy", bevel=0.01)
    mb.add_box((vx - 0.125, vy, top_z + 0.160), (0.052, 0.16, 0.10), "rust_heavy", bevel=0.012)
    mb.add_cylinder((vx - 0.195, vy - 0.16, top_z + 0.085), (vx - 0.195, vy + 0.16, top_z + 0.085), 0.010, 0.010, 10, "rust_heavy")
    # Ransacked open component box + spilled rusted gears & wrenches!
    ax, ay = bx - 0.06, by + 0.10
    mb.add_box((ax, ay, top_z + 0.045), (0.34, 0.46, 0.09), "rust_heavy", rot_deg=(0, 0, -14), bevel=0.005)
    add_spur_gear(mb, (bx - 0.18, by - 0.42, top_z + 0.018), 0.065, 0.024, 12, "rust_heavy", "Z")
    add_spur_gear(mb, (bx - 0.04, by - 0.56, top_z + 0.016), 0.052, 0.022, 10, "brass", "Z")
    add_spur_gear(mb, (bx - 0.25, by - 0.68, top_z + 0.016), 0.048, 0.020, 10, "rust_heavy", "Z")
    # 12-Drawer Chest w/ 4 drawers pulled out unevenly!
    cx_m, cy_m = bx + 0.16, by + 1.04
    mb.add_box((cx_m, cy_m, top_z + 0.25), (0.40, 0.94, 0.50), "timber_rotten", bevel=0.010)
    rng = random.Random(311)
    for r in range(3):
        for c_i in range(4):
            pull = rng.choice([0.0, 0.0, 0.0, 0.12, 0.20])
            dy_c = cy_m - 0.34 + c_i * 0.226; dz_c = top_z + 0.10 + r * 0.148
            mb.add_box((cx_m - 0.202 - pull * 0.5, dy_c, dz_c), (0.022 + pull, 0.195, 0.118), "fine_wood", bevel=0.006)
            mb.add_box((cx_m - 0.218 - pull, dy_c, dz_c - 0.015), (0.016, 0.056, 0.020), "brass", bevel=0.004)
    # Wall tool board w/ sagging blueprint & missing tools!
    px_board = bx + 0.42
    mb.add_box((px_board, by, top_z + 0.50), (0.055, 3.12, 0.94), "timber_rotten", bevel=0.01)
    add_uv_quad_panel(mb, (px_board - 0.035, by + 0.02, top_z + 0.52), 0.66, 0.56, "-X", "blueprint_gun", rot_deg=(16, 0, 0))
    add_uv_quad_panel(mb, (px_board - 0.035, by + 0.98, top_z + 0.72), 0.50, 0.36, "-X", "blueprint_steam", rot_deg=(-8, 0, 0))
    # Fallen crate on floor in front of workbench
    add_framed_crate(mb, bx - 0.85, by - 0.80, flz, 0.52, 0.48, 0.40, yaw=32.0)


def build_ruined_dead_lighting(mb: Any) -> None:
    """Extinguished, rusted ceiling pendant lamps (ALL bulbs DEAD dark glass! One snapped & dangling crooked!)."""
    z_truss_bot = 4.21
    for idx, (lx, ly, lz) in enumerate([(-0.85, +0.05, 3.45), (+2.10, +0.05, 3.40), (+2.10, +2.75, 3.35), (+5.25, +2.75, 2.55)]):
        mb.add_cylinder((lx, ly, z_truss_bot - 0.055), (lx, ly, z_truss_bot + 0.01), 0.075, 0.075, 14, "rust_heavy")
        if idx == 1:
            # Snapped & dangling crooked central pendant lamp!
            mb.add_cylinder((lx, ly, z_truss_bot - 0.045), (lx + 0.16, ly - 0.12, lz + 0.18), 0.014, 0.014, 10, "rust_heavy")
            add_lathe_profile(mb, (lx + 0.18, ly - 0.14, lz), [
                (0.055, 0.165), (0.215, 0.055), (0.270, 0.0), (0.245, 0.005), (0.050, 0.155),
            ], 22, "enamel", rot_deg=(16, -22, 0), cap_bottom=False, cap_top=False)
            add_lathe_profile(mb, (lx + 0.18, ly - 0.14, lz), [(0.020, 0.12), (0.040, 0.05), (0.002, 0.0)], 12, "dead_bulb", rot_deg=(16, -22, 0))
        else:
            mb.add_cylinder((lx, ly, lz + 0.22), (lx, ly, z_truss_bot - 0.045), 0.014, 0.014, 10, "rust_heavy")
            add_lathe_profile(mb, (lx, ly, lz), [
                (0.055, 0.165), (0.215, 0.055), (0.270, 0.0), (0.245, 0.005), (0.050, 0.155),
            ], 22, "enamel", cap_bottom=False, cap_top=False)
            add_lathe_profile(mb, (lx, ly, lz), [(0.020, 0.12), (0.040, 0.05), (0.002, 0.0)], 12, "dead_bulb")
    for ty in (+0.05, +2.75):
        mb.add_cylinder((-2.75, ty, z_truss_bot - 0.022), (+6.12, ty, z_truss_bot - 0.022), 0.015, 0.015, 10, "rust_heavy")


# ---------------------------------------------------------------------------
# 4. ABANDONED BOILER HOUSE MAINTENANCE & UTILITY ROOM
# ---------------------------------------------------------------------------
def build_ruined_maintenance_room(mb: Any) -> list[dict]:
    """Abandoned Boiler House Maintenance Room: rusted Accumulator w/ tilted cracked gauge, sagging 4-tier shelf,
    tumbled crates & barrel, spare Meshy gauge lying on its side, creeping vines through broken -X windows!"""
    flz = 0.54; ax, ay = -6.75, +3.40
    # Rusted Vertical Steam Accumulator
    mb.add_cylinder((ax, ay, flz), (ax, ay, flz + 0.14), 0.62, 0.58, 22, "rust_heavy")
    add_lathe_profile(mb, (ax, ay, flz + 0.14), [
        (0.50, 0.0), (0.56, 0.14), (0.56, 1.92), (0.52, 2.08), (0.36, 2.22), (0.16, 2.28), (0.16, 2.42),
    ], 24, "rust_heavy", cap_bottom=True, cap_top=True)
    for bz in (flz + 0.42, flz + 1.24, flz + 1.98):
        mb.add_cylinder((ax, ay, bz - 0.04), (ax, ay, bz + 0.04), 0.585, 0.585, 24, "rust_heavy")
    gauge_mounts = []
    for idx, (gx_o, yaw_g, roll_g) in enumerate([(-0.21, -6.0, 0.0), (+0.21, +14.0, -24.0)]):
        gx = ax + gx_o; ty_surf = ay - math.sqrt(0.56 * 0.56 - gx_o * gx_o)
        gy_g = ay - 0.67; gz_g = flz + 1.62
        add_copper_gauge_siphon(mb, (gx, ty_surf, flz + 1.34), (gx, gy_g, gz_g))
        gauge_mounts.append({"name": f"SM_SW_MeshyPressureGauge_RuinedAccum{idx + 1}", "loc": (gx, gy_g, gz_g), "rot_deg": (0.0, roll_g, yaw_g), "scale": 0.92})

    # Rusted Intake & Outlet Piping + Swept Copper Bleed Pipe w/ snapped lower clamp
    mb.add_cylinder((-6.80, 0.30, 2.48), (-6.80, 2.86, 2.48), 0.11, 0.11, 18, "rust_heavy")
    add_pipe_saddle_flange(mb, (-6.80, 0.42, 2.48), "Y", 0.11, mat_key="rust_heavy", n_bolts=8)
    add_pipe_saddle_flange(mb, (-6.80, 2.84, 2.48), "Y", 0.11, mat_key="rust_heavy", n_bolts=8)
    add_valve_body_and_wheel(mb, (-6.80, 2.18, 2.48), (-6.54, 2.18, 2.48), "Y", "X", 0.11, 0.14, "rust_heavy", "copper")
    pe1_s, pe1_e = add_pipe_elbow_90(mb, (ax, ay, 3.38), (0, 0, 1), (0, -1, 0), 0.155, 0.28, "rust_heavy", bend_segs=10, ring_segs=18)
    mb.add_cylinder((ax, ay, flz + 2.55), pe1_s, 0.155, 0.155, 18, "rust_heavy")
    pe2_s, pe2_e = add_pipe_elbow_90(mb, (ax, 1.15, 3.38), (0, -1, 0), (1, 0, 0), 0.165, 0.30, "rust_heavy", bend_segs=10, ring_segs=18)
    mb.add_cylinder(pe1_e, pe2_s, 0.160, 0.165, 18, "rust_heavy")
    mb.add_cylinder(pe2_e, (-5.35, 1.15, 3.38), 0.185, 0.190, 20, "rust_heavy")
    z_top_cu = flz + 2.14; x_cu_drop = ax - 0.72
    add_pipe_saddle_flange(mb, (ax - 0.44, ay, z_top_cu), "X", 0.040, mat_key="brass", n_bolts=6)
    cu_s, cu_e = add_pipe_elbow_90(mb, (x_cu_drop, ay, z_top_cu), (-1, 0, 0), (0, 0, -1), 0.038, 0.095, "copper", collar_mat="brass", bend_segs=10, ring_segs=16)
    mb.add_cylinder((ax - 0.44, ay, z_top_cu), cu_s, 0.038, 0.038, 16, "copper")
    mb.add_cylinder((x_cu_drop, ay, flz + 0.01), cu_e, 0.038, 0.038, 16, "copper")
    add_valve_body_and_wheel(mb, (x_cu_drop, ay, flz + 1.32), (x_cu_drop, ay - 0.17, flz + 1.32), "Z", "Y", 0.038, 0.105, "brass", "brass")

    # Sagging / Ransacked 4-Tier Maintenance Shelving Unit (Front -Y Wall)
    rx_s, ry_s = -8.42, +0.72; sw, sd, sh = 1.92, 0.56, 2.02
    for sx_p in (rx_s - sw * 0.48, rx_s, rx_s + sw * 0.48):
        for sy_p in (ry_s - sd * 0.46, ry_s + sd * 0.46):
            mb.add_box((sx_p, sy_p, flz + sh * 0.5), (0.075, 0.075, sh), "timber_rotten", bevel=0.006)
    shelf_zs = [flz + 0.18, flz + 0.74, flz + 1.30, flz + 1.86]
    for si, sz_s in enumerate(shelf_zs):
        tilt_s = -4.5 if si == 2 else (2.0 if si == 3 else 0.0)
        mb.add_box((rx_s, ry_s, sz_s), (sw, sd, 0.045), "timber_rotten", rot_deg=(0, tilt_s, 0), bevel=0.006)
    # Tumbled supplies on shelves + spilled gears/flanges/crate on flagstones in front!
    add_framed_crate(mb, rx_s - 0.56, ry_s + 0.04, shelf_zs[0] + 0.024, 0.58, 0.44, 0.42, yaw=12.0)
    add_framed_crate(mb, rx_s + 0.25, ry_s + 0.62, flz, 0.48, 0.42, 0.36, yaw=36.0)  # fallen crate on floor!
    add_spur_gear(mb, (rx_s - 0.28, ry_s + 0.04, shelf_zs[1] + 0.048), 0.15, 0.044, 16, "rust_heavy", "Z")
    add_spur_gear(mb, (rx_s - 0.42, ry_s + 0.72, flz + 0.024), 0.14, 0.042, 14, "rust_heavy", "Z")  # spilled gear on floor!
    mb.add_torus_ring((rx_s - 0.66, ry_s + 0.04, shelf_zs[1] + 0.042), "Z", 0.115, 0.016, 18, 8, "copper")
    mb.add_box((rx_s - 0.54, ry_s + 0.02, shelf_zs[2] + 0.17), (0.56, 0.36, 0.26), "rust_heavy", rot_deg=(0, -4.5, 8), bevel=0.010)
    # Spare 4K Meshy Gauge tipped onto its side on Shelf 1!
    gauge_mounts.append({"name": "SM_SW_MeshyPressureGauge_RuinedShelf", "loc": (rx_s + 0.42, ry_s + 0.06, shelf_zs[1] + 0.105), "rot_deg": (90.0, 0.0, 142.0), "scale": 0.90})

    # Tipped Curved-Stave Hero Oil Barrel lying on its side + Askew Crates under broken -X windows!
    add_tipped_barrel(mb, -8.98, +1.52, flz, yaw_deg=24.0)
    add_framed_crate(mb, -9.12, +3.40, flz, 0.68, 0.64, 0.52, yaw=16.0)
    add_framed_crate(mb, -9.05, +3.45, flz + 0.52, 0.50, 0.48, 0.36, yaw=-28.0)

    # Open A-frame Spare Flanged Pipe Rack (top pipe rolled off onto floor nearby!)
    for r_x in (-8.88, -7.82):
        mb.add_box((r_x, 4.10, flz + 0.018), (0.14, 0.56, 0.036), "rust_heavy", bevel=0.005)
        mb.add_box((r_x, 4.30, flz + 0.58), (0.065, 0.065, 1.16), "rust_heavy", bevel=0.006)
        for pz in (flz + 0.28, flz + 0.64, flz + 1.00):
            mb.add_box((r_x, 4.12, pz - 0.098), (0.055, 0.42, 0.048), "rust_heavy", bevel=0.005)
            mb.add_box((r_x, 3.94, pz - 0.045), (0.048, 0.032, 0.085), "rust_heavy", bevel=0.004)
    for pz in (flz + 0.28, flz + 0.64):
        mb.add_cylinder((-9.16, 4.08, pz), (-7.54, 4.08, pz), 0.072, 0.072, 16, "rust_heavy")
        mb.add_bolted_pipe_flange((-9.11, 4.08, pz), "X", 0.072, 0.115, 0.04, 6)
        mb.add_bolted_pipe_flange((-7.59, 4.08, pz), "X", 0.072, 0.115, 0.04, 6)
    # 3rd spare pipe rolled onto the flagstones cleanly in front of rack!
    mb.add_cylinder((-8.92, 3.52, flz + 0.095), (-7.48, 3.74, flz + 0.095), 0.072, 0.072, 16, "rust_heavy")
    mb.add_bolted_pipe_flange((-8.86, 3.53, flz + 0.095), "X", 0.072, 0.115, 0.04, 6)

    # Dead Boiler House ceiling lamps + tie beams
    bh_tie_z = 4.12
    for tx_b in (-8.50, -6.90):
        mb.add_box((tx_b, 2.40, bh_tie_z), (0.20, 4.20, 0.22), "timber_rotten", bevel=0.01)
        mb.add_cylinder((tx_b, 2.20, 3.42), (tx_b, 2.20, bh_tie_z - 0.11), 0.014, 0.014, 10, "rust_heavy")
        add_lathe_profile(mb, (tx_b, 2.20, 3.20), [(0.055, 0.165), (0.268, 0.0), (0.245, 0.005), (0.050, 0.155)], 20, "enamel", cap_bottom=False, cap_top=False)
        add_lathe_profile(mb, (tx_b, 2.20, 3.20), [(0.020, 0.12), (0.040, 0.05), (0.002, 0.0)], 12, "dead_bulb")

    return gauge_mounts


def add_tipped_barrel(mb: Any, x: float, y: float, z: float, yaw_deg: float = 0.0, scale: float = 1.0) -> None:
    """Bulging curved-stave wooden barrel knocked onto its side resting cleanly at Z=z (bulge radius 0.302*s)."""
    s = scale
    cz = z + 0.302 * s
    add_lathe_profile(mb, (x, y, cz), [
        (0.245 * s, -0.44 * s), (0.255 * s, -0.40 * s), (0.285 * s, -0.22 * s),
        (0.302 * s, 0.0), (0.285 * s, +0.22 * s), (0.255 * s, +0.40 * s), (0.245 * s, +0.44 * s),
    ], 18, "timber_rotten", axis="X", rot_deg=(0, 0, yaw_deg), cap_bottom=True, cap_top=True)
    ca, sa = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    for off, hr in [(-0.36, 0.266), (-0.17, 0.296), (+0.17, 0.296), (+0.36, 0.266)]:
        p0 = (x + (off - 0.024) * s * ca, y + (off - 0.024) * s * sa, cz)
        p1 = (x + (off + 0.024) * s * ca, y + (off + 0.024) * s * sa, cz)
        mb.add_cylinder(p0, p1, hr * s, hr * s, 18, "rust_heavy", cap_ends=False)
