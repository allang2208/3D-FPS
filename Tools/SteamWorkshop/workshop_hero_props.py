"""High-Detail Hard-Surface Hero Prop Library for Redridge Steam Mechanical Workshop (V5 — Macro-Detail & New Workshop Layout Edition).

V5 Upgrades:
  1. Chief Engineer's Drafting & Inspection Desk RELOCATED into Main Workshop Hall back wall (X=+2.10, Y=+4.48, facing -Y)
     under the sunlit center factory window, with ALL 4 Image-1 red-circle defects upgraded to museum-grade macro fidelity:
     - Wall Valve-Tag & Key Rail: real brass S-hooks & split-ring loops physically hanging OVER each wall peg + punched brass
       valve tags & antique keys (0mm air gap — ZERO floating discs!).
     - Sloped Drafting Lectern: machined hexagonal knurled brass drafting weight + hinged brass drafting compass/dividers
       + brass T-square resting 100% flush on the 2K Steam Blueprint.
     - Inkwell, Dip-Pen, Scrolls & Ledger: octagonal dark-amber glass ink bottle in stepped brass saucer tray w/ hinged lid +
       lathe-turned tapered ebony dip-pen w/ brass nib resting cleanly on the tray; THIN-WALLED HOLLOW rolled aged-parchment
       blueprint scrolls tied w/ leather cord & brass bands; tooled leather-bound open engineering ledger w/ arched cream pages.
     - Museum-Grade Victorian Brass Oil Lantern: TRUE transparent clear glass hurricane globe enclosing an internal perforated
       brass burner basket & warm glowing flame core, ringed by 4 curved side air-draft tubes, twin guard rings, wick knob & bail.
  2. Forged Glowing Broadsword Blank + Heavy Blacksmith Tongs resting 0.00mm FLUSH on the exact measured Meshy Drop-Hammer anvil
     top (Z=1.055m) with multi-stage double-edge blade, recessed fuller, ricasso, tapered tang & heat-gradient shader (ZERO floating pink bar!).
  3. Turned Operator Workshop Stool (`add_hero_stool`) with dished walnut seat, splayed legs, circular footrest ring & iron ferrules.
  4. Boiler House Interior transformed into a packed, walkable Maintenance & Utility Storage Room (`build_hero_maintenance_room`):
     - Keeps Hero Vertical Riveted Steam Accumulator + Dual Reused 4K Meshy Pressure Gauges + Swept Copper/Iron Piping + Open Pipe Rack.
     - Adds Tall 4-Tier Heavy Industrial Maintenance Shelving Unit (front -Y wall, stocked w/ spare 4K Meshy Pressure Gauge, gears,
       bolted flanges, stacked copper gaskets, brass oilers, valve handwheels & parts boxes), Low Utility Crates & Hero Barrels
       under -X windows alongside reused Direct3D SM_SW_ScrapIronBin_Maint, plus Pier-Mounted Heavy Maintenance Tool Board.
"""
from __future__ import annotations

import math
import random
from typing import Any

import bmesh
from mathutils import Euler, Matrix, Vector


# ---------------------------------------------------------------------------
# Lathe / Revolved Profile, Rivets, Gears & True Swept Industrial Pipe Fittings
# ---------------------------------------------------------------------------
def add_lathe_profile(
    mb: Any,
    origin: tuple[float, float, float],
    profile_rz: list[tuple[float, float]],
    segs: int,
    mat_key: str,
    axis: str = "Z",
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
    cap_bottom: bool = True,
    cap_top: bool = True,
) -> None:
    mi = mb._mat_idx(mat_key)
    c = Vector(origin)
    m_rot = Euler((math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])), "XYZ").to_matrix().to_4x4()
    if axis == "X":
        m_rot = m_rot @ Matrix.Rotation(math.radians(90.0), 4, "Y")
    elif axis == "Y":
        m_rot = m_rot @ Matrix.Rotation(math.radians(-90.0), 4, "X")

    rings = []
    for r, z in profile_rz:
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            p_loc = Vector((r * math.cos(a), r * math.sin(a), z))
            ring.append(mb.bm.verts.new(c + (m_rot @ p_loc)))
        rings.append(ring)

    faces = []
    for k in range(len(rings) - 1):
        ra, rb = rings[k], rings[k + 1]
        for i in range(segs):
            inext = (i + 1) % segs
            f = mb.bm.faces.new((ra[i], ra[inext], rb[inext], rb[i]))
            f.smooth = True
            faces.append(f)

    if cap_bottom and profile_rz[0][0] > 1e-4:
        v_bot = mb.bm.verts.new(c + (m_rot @ Vector((0.0, 0.0, profile_rz[0][1]))))
        for i in range(segs):
            inext = (i + 1) % segs
            f = mb.bm.faces.new((v_bot, rings[0][inext], rings[0][i]))
            f.smooth = False
            faces.append(f)
    if cap_top and profile_rz[-1][0] > 1e-4:
        v_top = mb.bm.verts.new(c + (m_rot @ Vector((0.0, 0.0, profile_rz[-1][1]))))
        for i in range(segs):
            inext = (i + 1) % segs
            f = mb.bm.faces.new((v_top, rings[-1][i], rings[-1][inext]))
            f.smooth = False
            faces.append(f)

    bmesh.ops.recalc_face_normals(mb.bm, faces=faces)
    inv_rot = m_rot.inverted()
    avg_r = max(sum(r for r, _ in profile_rz) / max(len(profile_rz), 1), 0.05)
    for f in faces:
        f.material_index = mi
        lnrm = inv_rot @ f.normal
        is_cap = abs(lnrm.z) > 0.85
        for lp in f.loops:
            lc = inv_rot @ (lp.vert.co - c)
            if is_cap:
                lp[mb.uv_layer].uv = (lc.x, lc.y)
            else:
                lp[mb.uv_layer].uv = (math.atan2(lc.y, lc.x) * avg_r, lc.z)


def add_rivet_row(mb: Any, p0: tuple[float, float, float], p1: tuple[float, float, float],
                  normal_dir: tuple[float, float, float], count: int, r_head: float = 0.011, mat_key: str = "iron") -> None:
    v0, v1 = Vector(p0), Vector(p1)
    n = Vector(normal_dir).normalized()
    for i in range(count):
        t = (i + 0.5) / max(count, 1)
        pt = v0.lerp(v1, t)
        mb.add_cylinder(tuple(pt - n * 0.004), tuple(pt + n * (r_head * 0.85)), r_head, r_head * 0.65, 8, mat_key)


def add_pipe_elbow_90(
    mb: Any,
    corner_pt: tuple[float, float, float],
    dir_in: tuple[float, float, float],
    dir_out: tuple[float, float, float],
    pipe_r: float,
    bend_r: float,
    mat_key: str,
    collar_mat: str | None = None,
    bend_segs: int = 10,
    ring_segs: int = 16,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    c = Vector(corner_pt)
    u_in = Vector(dir_in).normalized()
    u_out = Vector(dir_out).normalized()
    arc_c = c - u_in * bend_r + u_out * bend_r
    n_plane = u_in.cross(u_out).normalized()
    p_start = c - u_in * bend_r
    p_end   = c + u_out * bend_r

    mi = mb._mat_idx(mat_key)
    rings = []
    for k in range(bend_segs + 1):
        theta = (math.pi * 0.5) * (k / bend_segs)
        rad_dir = (-u_out) * math.cos(theta) + u_in * math.sin(theta)
        spine = arc_c + rad_dir * bend_r
        ring = []
        for j in range(ring_segs):
            phi = 2.0 * math.pi * j / ring_segs
            pt = spine + (rad_dir * math.cos(phi) + n_plane * math.sin(phi)) * (pipe_r * 1.05)
            ring.append(mb.bm.verts.new(pt))
        rings.append(ring)

    faces = []
    arc_len = (math.pi * 0.5) * bend_r
    for k in range(bend_segs):
        ra, rb = rings[k], rings[k + 1]
        v0 = arc_len * (k / bend_segs)
        v1 = arc_len * ((k + 1) / bend_segs)
        for j in range(ring_segs):
            jn = (j + 1) % ring_segs
            f = mb.bm.faces.new((ra[j], ra[jn], rb[jn], rb[j]))
            f.smooth = True
            f.material_index = mi
            u0 = 2.0 * math.pi * pipe_r * (j / ring_segs)
            u1 = 2.0 * math.pi * pipe_r * ((j + 1) / ring_segs)
            for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[mb.uv_layer].uv = uv
            faces.append(f)
    bmesh.ops.recalc_face_normals(mb.bm, faces=faces)

    cm = collar_mat or mat_key
    col_len = max(0.022, pipe_r * 0.58)
    nut_len = max(0.020, pipe_r * 0.48)
    mb.add_cylinder(tuple(p_start - u_in * (col_len * 0.6)), tuple(p_start + u_in * (col_len * 0.5)), pipe_r * 1.24, pipe_r * 1.24, 16, cm)
    mb.add_cylinder(tuple(p_start - u_in * (col_len * 0.6 + nut_len)), tuple(p_start - u_in * (col_len * 0.55)), pipe_r * 1.38, pipe_r * 1.38, 6, cm)
    mb.add_cylinder(tuple(p_end - u_out * (col_len * 0.5)), tuple(p_end + u_out * (col_len * 0.6)), pipe_r * 1.24, pipe_r * 1.24, 16, cm)
    mb.add_cylinder(tuple(p_end + u_out * (col_len * 0.55)), tuple(p_end + u_out * (col_len * 0.6 + nut_len)), pipe_r * 1.38, pipe_r * 1.38, 6, cm)
    return tuple(p_start), tuple(p_end)


def add_pipe_saddle_flange(
    mb: Any, pt: tuple[float, float, float], axis: str, pipe_r: float,
    mat_key: str = "forge_iron", bolt_mat: str = "steel", n_bolts: int = 6,
) -> None:
    fl_r = pipe_r * 1.85; boss_r = pipe_r * 1.32
    thk = max(0.026, pipe_r * 0.52); b_r = 0.5 * (boss_r + fl_r); bolt_rad = max(0.008, pipe_r * 0.16)
    d_vec = Vector((1, 0, 0)) if axis == "X" else (Vector((0, 1, 0)) if axis == "Y" else Vector((0, 0, 1)))
    t1 = Vector((0, 1, 0)) if axis == "X" else Vector((1, 0, 0))
    t2 = d_vec.cross(t1); c = Vector(pt)
    mb.add_cylinder(tuple(c - d_vec * (thk * 0.5)), tuple(c + d_vec * (thk * 0.5)), fl_r, fl_r, 18, mat_key)
    mb.add_cylinder(tuple(c - d_vec * (thk * 1.15)), tuple(c + d_vec * (thk * 1.15)), boss_r, boss_r, 16, mat_key)
    for i in range(n_bolts):
        a = 2.0 * math.pi * i / n_bolts
        bp = c + (t1 * math.cos(a) + t2 * math.sin(a)) * b_r
        mb.add_cylinder(tuple(bp - d_vec * (thk * 0.85)), tuple(bp + d_vec * (thk * 0.85)), bolt_rad, bolt_rad, 6, bolt_mat)


def add_pipe_clamp(mb: Any, pipe_pt: tuple[float, float, float], pipe_axis: str,
                   anchor_pt: tuple[float, float, float], pipe_r: float, mat_key: str = "brass") -> None:
    c = Vector(pipe_pt); a = Vector(anchor_pt)
    d_ax = Vector((1, 0, 0)) if pipe_axis == "X" else (Vector((0, 1, 0)) if pipe_axis == "Y" else Vector((0, 0, 1)))
    w = max(0.024, pipe_r * 0.55)
    mb.add_cylinder(tuple(c - d_ax * (w * 0.5)), tuple(c + d_ax * (w * 0.5)), pipe_r * 1.26, pipe_r * 1.26, 16, mat_key)
    mb.add_beam(tuple(c), tuple(a), w * 0.85, w * 0.85, mat_key, bevel=0.003)
    n_anc = (c - a).normalized()
    mb.add_cylinder(tuple(a - n_anc * 0.012), tuple(a + n_anc * 0.018), w * 1.35, w * 1.25, 12, mat_key)


def add_valve_body_and_wheel(
    mb: Any, pipe_pt: tuple[float, float, float], wheel_pt: tuple[float, float, float],
    pipe_axis: str, wheel_axis: str, pipe_r: float, wheel_r: float, body_mat: str, wheel_mat: str,
) -> None:
    p0, p1 = Vector(pipe_pt), Vector(wheel_pt)
    d_pipe = Vector((1, 0, 0)) if pipe_axis == "X" else (Vector((0, 1, 0)) if pipe_axis == "Y" else Vector((0, 0, 1)))
    d_stem = (p1 - p0).normalized()
    b_len = max(0.07, pipe_r * 1.65)
    mb.add_cylinder(tuple(p0 - d_pipe * b_len), tuple(p0 + d_pipe * b_len), pipe_r * 1.36, pipe_r * 1.36, 16, body_mat)
    mb.add_cylinder(tuple(p0 - d_pipe * (b_len + 0.025)), tuple(p0 - d_pipe * (b_len - 0.005)), pipe_r * 1.52, pipe_r * 1.52, 6, body_mat)
    mb.add_cylinder(tuple(p0 + d_pipe * (b_len - 0.005)), tuple(p0 + d_pipe * (b_len + 0.025)), pipe_r * 1.52, pipe_r * 1.52, 6, body_mat)
    mid = p0.lerp(p1, 0.48)
    mb.add_cylinder(tuple(p0), tuple(mid), max(0.030, pipe_r * 0.92), max(0.022, pipe_r * 0.65), 14, body_mat)
    mb.add_cylinder(tuple(mid - d_stem * 0.015), tuple(mid + d_stem * 0.018), max(0.026, pipe_r * 0.72), max(0.026, pipe_r * 0.72), 6, "brass")
    mb.add_cylinder(tuple(mid), tuple(p1), max(0.011, pipe_r * 0.28), max(0.011, pipe_r * 0.28), 10, "steel")
    mb.add_cylinder(tuple(p1 - d_stem * 0.022), tuple(p1 + d_stem * 0.022), wheel_r * 0.26, wheel_r * 0.24, 12, wheel_mat)
    mb.add_cylinder(tuple(p1 + d_stem * 0.020), tuple(p1 + d_stem * 0.036), wheel_r * 0.14, wheel_r * 0.14, 6, "steel")
    mb.add_torus_ring(wheel_pt, wheel_axis, wheel_r, max(0.013, wheel_r * 0.13), 20, 8, wheel_mat)
    wx, wy, wz = wheel_pt
    for k in range(4):
        a = k * (math.pi * 0.5)
        ca, sa = math.cos(a) * wheel_r, math.sin(a) * wheel_r
        if wheel_axis == "X": end = (wx, wy + ca, wz + sa)
        elif wheel_axis == "Y": end = (wx + ca, wy, wz + sa)
        else: end = (wx + ca, wy + sa, wz)
        mb.add_beam(wheel_pt, end, max(0.012, wheel_r * 0.12), max(0.012, wheel_r * 0.12), wheel_mat, bevel=0.0)


def add_spur_gear(mb: Any, center: tuple[float, float, float], radius: float, thickness: float,
                  teeth: int, mat_key: str, axis: str = "Z") -> None:
    cx, cy, cz = center; ht = thickness * 0.5
    if axis == "Z":
        mb.add_cylinder((cx, cy, cz - ht), (cx, cy, cz + ht), radius * 0.86, radius * 0.86, 18, mat_key)
        mb.add_cylinder((cx, cy, cz - ht * 1.45), (cx, cy, cz + ht * 1.45), radius * 0.34, radius * 0.34, 12, mat_key)
        for i in range(teeth):
            a = 2.0 * math.pi * i / teeth
            tw = max(0.008, (2.0 * math.pi * radius / teeth) * 0.42)
            mb.add_box((cx + math.cos(a) * radius * 0.92, cy + math.sin(a) * radius * 0.92, cz), (radius * 0.22, tw, thickness * 0.96), mat_key, rot_deg=(0, 0, math.degrees(a)))
    else:
        mb.add_cylinder((cx - ht, cy, cz), (cx + ht, cy, cz), radius * 0.86, radius * 0.86, 18, mat_key)
        mb.add_cylinder((cx - ht * 1.45, cy, cz), (cx + ht * 1.45, cy, cz), radius * 0.34, radius * 0.34, 12, mat_key)
        for i in range(teeth):
            a = 2.0 * math.pi * i / teeth
            tw = max(0.008, (2.0 * math.pi * radius / teeth) * 0.42)
            mb.add_box((cx, cy + math.cos(a) * radius * 0.92, cz + math.sin(a) * radius * 0.92), (thickness * 0.96, radius * 0.22, tw), mat_key, rot_deg=(math.degrees(a), 0, 0))


def add_uv_quad_panel(mb: Any, center: tuple[float, float, float], width: float, height: float,
                      normal_axis: str, mat_key: str, rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> None:
    mi = mb._mat_idx(mat_key); c = Vector(center); hw, hh = width * 0.5, height * 0.5
    if normal_axis == "-X":
        local = [Vector((0, -hw, -hh)), Vector((0, +hw, -hh)), Vector((0, +hw, +hh)), Vector((0, -hw, +hh))]
    elif normal_axis == "+X":
        local = [Vector((0, +hw, -hh)), Vector((0, -hw, -hh)), Vector((0, -hw, +hh)), Vector((0, +hw, +hh))]
    elif normal_axis == "-Y":
        local = [Vector((-hw, 0, -hh)), Vector((+hw, 0, -hh)), Vector((+hw, 0, +hh)), Vector((-hw, 0, +hh))]
    elif normal_axis == "+Z":
        local = [Vector((-hw, -hh, 0)), Vector((+hw, -hh, 0)), Vector((+hw, +hh, 0)), Vector((-hw, +hh, 0))]
    else:
        local = [Vector((+hw, 0, -hh)), Vector((-hw, 0, -hh)), Vector((-hw, 0, +hh)), Vector((+hw, 0, +hh))]
    m_rot = Euler((math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])), "XYZ").to_matrix().to_4x4()
    vs = [mb.bm.verts.new(c + (m_rot @ p)) for p in local]
    f = mb.bm.faces.new(vs); f.material_index = mi
    for lp, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        lp[mb.uv_layer].uv = uv


def add_copper_gauge_siphon(mb: Any, tank_pt: tuple[float, float, float], gauge_center: tuple[float, float, float]) -> None:
    tx, ty, tz = tank_pt; gx, gy, gz = gauge_center
    add_pipe_saddle_flange(mb, (tx, ty, tz), "Y", 0.020, mat_key="brass", bolt_mat="steel", n_bolts=4)
    p_s, p_e = add_pipe_elbow_90(mb, (gx, gy, tz), (0, -1, 0), (0, 0, 1), 0.017, 0.042, "copper", collar_mat="brass", bend_segs=8, ring_segs=12)
    mb.add_cylinder((tx, ty, tz), p_s, 0.017, 0.017, 12, "copper")
    z_neck_bot = gz - 0.155
    mb.add_cylinder(p_e, (gx, gy, z_neck_bot), 0.017, 0.017, 12, "copper")
    z_loop = 0.5 * (p_e[2] + z_neck_bot) - 0.018
    mb.add_torus_ring((gx + 0.028, gy, z_loop), "Y", 0.030, 0.011, 18, 8, "copper")
    mb.add_cylinder((gx, gy, z_neck_bot - 0.032), (gx, gy, z_neck_bot + 0.012), 0.028, 0.028, 6, "brass")
    mb.add_box((gx + 0.032, gy, z_neck_bot - 0.016), (0.045, 0.012, 0.014), "brass", bevel=0.003)


def add_hero_stool(mb: Any, x: float, y: float, z: float) -> None:
    """Turned Victorian workshop stool: contoured dished walnut seat, 3 splayed legs, circular footrest ring & iron ferrules."""
    add_lathe_profile(mb, (x, y, z + 0.54), [
        (0.165, 0.0), (0.195, 0.015), (0.198, 0.048), (0.175, 0.056), (0.120, 0.048), (0.002, 0.046),
    ], 20, "fine_wood", cap_bottom=True, cap_top=False)
    for s_ang in (30, 150, 270):
        ar = math.radians(s_ang)
        p_top = (x + math.cos(ar) * 0.115, y + math.sin(ar) * 0.115, z + 0.545)
        p_bot = (x + math.cos(ar) * 0.205, y + math.sin(ar) * 0.205, z + 0.0)
        mb.add_cylinder(p_bot, p_top, 0.022, 0.024, 10, "timber")
        mb.add_cylinder(p_bot, (x + math.cos(ar) * 0.197, y + math.sin(ar) * 0.197, z + 0.045), 0.024, 0.024, 10, "forge_iron")
    mb.add_torus_ring((x, y, z + 0.18), "Z", 0.168, 0.012, 20, 8, "forge_iron")


def add_hero_brass_lantern(mb: Any, x: float, y: float, z: float) -> None:
    """Museum-grade Victorian Railroad / Machinist Brass Oil Lantern:
    Stepped spun-brass oil fount + fuel filler plug + side wick thumbwheel + REAL TRANSPARENT GLASS HURRICANE GLOBE
    housing an internal perforated brass flame burner & warm glowing flame core + twin curved air-draft side tubes +
    guard rings + vented chimney dome + curved wire bail carry handle!"""
    # 1. Stepped spun-brass base tank with foot flange & beaded rim
    add_lathe_profile(mb, (x, y, z), [
        (0.088, 0.0), (0.092, 0.010), (0.084, 0.020), (0.088, 0.036),
        (0.072, 0.068), (0.056, 0.084), (0.064, 0.094), (0.050, 0.102),
    ], 22, "brass", cap_bottom=True, cap_top=True)
    # Recessed brass fuel filler cap plug on shoulder + knurled side wick-raiser shaft & spoked thumbwheel!
    mb.add_cylinder((x - 0.055, y - 0.042, z + 0.052), (x - 0.066, y - 0.052, z + 0.066), 0.013, 0.011, 8, "copper")
    mb.add_cylinder((x + 0.054, y, z + 0.090), (x + 0.106, y, z + 0.090), 0.006, 0.006, 8, "brass")
    mb.add_cylinder((x + 0.100, y, z + 0.090), (x + 0.112, y, z + 0.090), 0.018, 0.018, 14, "brass")
    # 2. Internal perforated brass wick burner cone + warm glowing kerosene flame teardrop INSIDE the clear glass globe!
    add_lathe_profile(mb, (x, y, z + 0.100), [(0.034, 0.0), (0.028, 0.026), (0.018, 0.036)], 14, "copper")
    add_lathe_profile(mb, (x, y, z + 0.136), [
        (0.006, 0.0), (0.020, 0.016), (0.022, 0.038), (0.014, 0.062), (0.004, 0.080), (0.001, 0.088),
    ], 14, "lamp_bulb", cap_bottom=False, cap_top=False)
    # 3. REAL TRANSPARENT CLEAR GLASS HURRICANE GLOBE (thin-walled outer + inner profile!)
    add_lathe_profile(mb, (x, y, z + 0.100), [
        (0.046, 0.0), (0.056, 0.035), (0.064, 0.082), (0.056, 0.132), (0.045, 0.160),
        (0.042, 0.160), (0.053, 0.132), (0.060, 0.082), (0.053, 0.035), (0.043, 0.0),
    ], 22, "glass", cap_bottom=False, cap_top=False)
    # 4. Tiered perforated vented brass chimney hood + dark heat-patinated top cap
    add_lathe_profile(mb, (x, y, z + 0.258), [
        (0.052, 0.0), (0.092, 0.004), (0.090, 0.012), (0.064, 0.038), (0.054, 0.050),
        (0.044, 0.072), (0.056, 0.084), (0.054, 0.094), (0.032, 0.108), (0.014, 0.116),
    ], 22, "brass", cap_bottom=True, cap_top=True)
    # Small dark vent holes band around upper chimney collar
    mb.add_cylinder((x, y, z + 0.312), (x, y, z + 0.332), 0.046, 0.046, 16, "forge_iron")
    # 5. Twin classic railroad tubular air-draft side elbows (connecting fount shoulders cleanly to upper chimney dome!)
    for sx_t in (-1, +1):
        mb.add_cylinder((x + sx_t * 0.072, y, z + 0.065), (x + sx_t * 0.092, y, z + 0.105), 0.009, 0.009, 10, "brass")
        mb.add_cylinder((x + sx_t * 0.092, y, z + 0.105), (x + sx_t * 0.092, y, z + 0.260), 0.009, 0.009, 10, "brass")
        mb.add_cylinder((x + sx_t * 0.092, y, z + 0.260), (x + sx_t * 0.052, y, z + 0.322), 0.009, 0.009, 10, "brass")
    # Twin horizontal brass wire guard rings + 4 vertical guard wires protecting the glass globe
    for gz_r, gr_r in [(0.145, 0.070), (0.215, 0.070)]:
        mb.add_torus_ring((x, y, z + gz_r), "Z", gr_r, 0.0045, 20, 6, "brass")
    for ga in (45, 135, 225, 315):
        ar = math.radians(ga)
        mb.add_cylinder((x + math.cos(ar) * 0.068, y + math.sin(ar) * 0.068, z + 0.092),
                        (x + math.cos(ar) * 0.068, y + math.sin(ar) * 0.068, z + 0.264), 0.0045, 0.0045, 6, "brass")
    # Hinged top brass wire carry ring
    mb.add_torus_ring((x, y, z + 0.388), "Y", 0.032, 0.005, 16, 6, "brass")


def add_forged_broadsword_blank_on_anvil(mb: Any, hx: float, hy: float, z_anvil: float) -> None:
    """Multi-stage hand-forged glowing broadsword blank + heavy blacksmith tongs resting 0.00mm FLUSH on Drop-Hammer anvil die!
    Measured exact Meshy Drop-Hammer anvil top = 1.055m -> ZERO floating gap!"""
    # Blade lies along X, centered over anvil die (hx=-2.02, hy=+1.15); hot forged double-edge tip on -X/center, cooled tang + tongs on +X!
    # 1. Main forged blade body (tapered bevel diamond cross-section with central fuller groove, bottom exact at z_anvil!)
    b_thick = 0.022
    zc = z_anvil + b_thick * 0.5
    # Hot-forging center & tip section (X in [hx-0.30, hx+0.12]) -> uses temperature-gradient hot_steel shader!
    mb.add_box((hx - 0.08, hy, zc), (0.40, 0.076, b_thick), "hot_steel", bevel=0.006)
    # Tapered forged sword tip triangle/bevel extending to hx-0.36
    mb.add_box((hx - 0.30, hy, zc), (0.14, 0.048, b_thick * 0.85), "hot_steel", rot_deg=(0, 0, 0), bevel=0.006)
    mb.add_box((hx - 0.37, hy, zc - 0.002), (0.08, 0.024, b_thick * 0.65), "hot_steel", bevel=0.004)
    # Forged ricasso shoulder step (transitioning to cooled dark steel!)
    mb.add_box((hx + 0.16, hy, zc), (0.09, 0.064, b_thick * 1.05), "forge_iron", bevel=0.005)
    # Narrow tapered forged tang gripped inside the blacksmith tongs!
    mb.add_box((hx + 0.28, hy, zc - 0.001), (0.18, 0.024, b_thick * 0.78), "forge_iron", bevel=0.004)
    # 2. Heavy Forged Blacksmith Box-Jaw Tongs clamping tightly around the sword tang & resting solidly on the anvil front edge!
    # Twin gripping jaws around tang (hx+0.25..hx+0.36)
    for sy_j in (-0.018, +0.018):
        mb.add_box((hx + 0.30, hy + sy_j, zc), (0.12, 0.014, 0.022), "steel", bevel=0.003)
    # Hinged forge rivet boss at hx+0.38
    mb.add_cylinder((hx + 0.38, hy, z_anvil + 0.001), (hx + 0.38, hy, z_anvil + 0.032), 0.020, 0.020, 12, "forge_iron")
    mb.add_cylinder((hx + 0.38, hy, z_anvil), (hx + 0.38, hy, z_anvil + 0.036), 0.009, 0.009, 8, "steel")
    # Twin long forged iron tong reins extending cleanly toward operator (+X), held by an iron locking ring!
    mb.add_beam((hx + 0.38, hy, zc), (hx + 0.78, hy - 0.036, zc - 0.004), 0.014, 0.012, "forge_iron", bevel=0.002)
    mb.add_beam((hx + 0.38, hy, zc), (hx + 0.78, hy + 0.036, zc - 0.004), 0.014, 0.012, "forge_iron", bevel=0.002)
    mb.add_torus_ring((hx + 0.64, hy, zc - 0.002), "X", 0.036, 0.006, 12, 6, "iron")  # tong locking rein ring!


# ---------------------------------------------------------------------------
# 1. HERO FORGING HEARTH + AXIS-ALIGNED RIVETED IRON HOOD + SPIRAL-VOLUTE BLOWER + ZERO-CLIP BILLET STAND
# ---------------------------------------------------------------------------
def build_hero_forge_hearth(mb: Any, flz: float = 0.12) -> None:
    fx, fy = -2.02, +4.20

    mb.add_box((fx, fy, flz + 0.45), (1.58, 1.58, 0.90), "brick", bevel=0.015)
    mb.add_box((fx, fy, flz + 0.94), (1.68, 1.68, 0.09), "stone", bevel=0.018)
    mb.add_box((fx + 0.72, fy, flz + 0.34), (0.20, 0.76, 0.56), "forge_iron", bevel=0.008)
    mb.add_box((fx - 0.60, fy, flz + 1.40), (0.34, 1.54, 0.84), "brick_dark", bevel=0.01)
    mb.add_box((fx + 0.06, fy + 0.62, flz + 1.36), (1.24, 0.30, 0.76), "brick_dark", bevel=0.01)

    pot_x, pot_y = fx + 0.10, fy - 0.06
    mb.add_box((pot_x, pot_y, flz + 1.015), (1.04, 1.04, 0.055), "forge_iron", bevel=0.01)
    add_lathe_profile(mb, (pot_x, pot_y, flz + 0.985), [(0.34, 0.02), (0.28, 0.065), (0.16, 0.105), (0.03, 0.125)], 18, "ember", cap_bottom=False, cap_top=True)

    rng = random.Random(9042)
    for k in range(135):
        rad_f = (rng.random() ** 0.65) * 0.46
        ang = rng.uniform(0.0, 2.0 * math.pi)
        cx_k = pot_x + math.cos(ang) * rad_f; cy_k = pot_y + math.sin(ang) * rad_f
        dome_z = 0.165 * max(0.0, 1.0 - (rad_f / 0.50) ** 1.65)
        sz = rng.uniform(0.050, 0.108) * (1.15 - 0.30 * (rad_f / 0.48))
        is_hot = (rad_f < 0.22 and rng.random() < 0.60) or (rad_f < 0.32 and rng.random() < 0.20)
        mb.add_box((cx_k, cy_k, flz + 1.035 + dome_z + rng.uniform(-0.012, 0.020)),
                   (sz * rng.uniform(0.8, 1.35), sz * rng.uniform(0.75, 1.25), sz * rng.uniform(0.55, 0.95)),
                   "ember_coal" if is_hot else "coal_char", rot_deg=(rng.uniform(0, 180), rng.uniform(0, 180), rng.uniform(0, 180)), bevel=sz * 0.16)
    for k in range(60):
        ang = (2.0 * math.pi * k / 60.0) + rng.uniform(-0.04, 0.04); rad_f = rng.uniform(0.32, 0.47)
        sz = rng.uniform(0.055, 0.095)
        mb.add_box((pot_x + math.cos(ang) * rad_f, pot_y + math.sin(ang) * rad_f, flz + 1.055 + rng.uniform(-0.008, 0.028)),
                   (sz * rng.uniform(0.85, 1.3), sz * rng.uniform(0.8, 1.25), sz * rng.uniform(0.55, 0.85)),
                   "coal_char", rot_deg=(rng.uniform(0, 180), rng.uniform(0, 180), rng.uniform(0, 180)), bevel=sz * 0.15)

    # Hero Spiral-Volute Cast-Iron Hand-Cranked Forge Blower
    bl_x, bl_y, bl_z = fx + 1.02, fy - 0.56, flz + 0.72
    mb.add_cylinder((bl_x, bl_y, flz + 0.18), (bl_x, bl_y, bl_z - 0.22), 0.048, 0.038, 14, "forge_iron")
    mb.add_cylinder((bl_x, bl_y, flz + 0.14), (bl_x, bl_y, flz + 0.24), 0.068, 0.052, 14, "iron")
    for leg_a in (30, 150, 270):
        ar = math.radians(leg_a)
        fx_l, fy_l = bl_x + math.cos(ar) * 0.22, bl_y + math.sin(ar) * 0.22
        mb.add_beam((bl_x, bl_y, flz + 0.20), (fx_l, fy_l, flz + 0.02), 0.042, 0.048, "forge_iron", bevel=0.006)
        mb.add_cylinder((fx_l, fy_l, flz), (fx_l, fy_l, flz + 0.026), 0.045, 0.040, 10, "iron")
    add_lathe_profile(mb, (bl_x, bl_y, bl_z), [
        (0.16, -0.075), (0.215, -0.055), (0.225, -0.015), (0.248, -0.015),
        (0.248, +0.015), (0.225, +0.015), (0.215, +0.055), (0.16, +0.075),
    ], 22, "forge_iron", axis="X", cap_bottom=True, cap_top=True)
    for bi in range(12):
        ba = 2.0 * math.pi * bi / 12
        mb.add_cylinder((bl_x - 0.026, bl_y + math.cos(ba) * 0.236, bl_z + math.sin(ba) * 0.236),
                        (bl_x + 0.026, bl_y + math.cos(ba) * 0.236, bl_z + math.sin(ba) * 0.236), 0.009, 0.009, 6, "steel")
    mb.add_torus_ring((bl_x - 0.076, bl_y, bl_z), "X", 0.11, 0.014, 18, 8, "brass")
    for gi in range(6):
        ga = math.radians(gi * 30.0)
        mb.add_beam((bl_x - 0.078 - gi * 0.001, bl_y - math.cos(ga) * 0.105, bl_z - math.sin(ga) * 0.105),
                    (bl_x - 0.078 - gi * 0.001, bl_y + math.cos(ga) * 0.105, bl_z + math.sin(ga) * 0.105), 0.008, 0.008, "brass", bevel=0.0)
    add_lathe_profile(mb, (bl_x + 0.075, bl_y, bl_z), [
        (0.115, 0.0), (0.112, 0.045), (0.092, 0.068), (0.042, 0.072), (0.036, 0.105),
    ], 18, "iron", axis="X", cap_bottom=False, cap_top=True)
    mb.add_cylinder((bl_x + 0.165, bl_y, bl_z), (bl_x + 0.195, bl_y, bl_z), 0.032, 0.028, 12, "steel")
    mb.add_beam((bl_x + 0.185, bl_y, bl_z), (bl_x + 0.185, bl_y - 0.18, bl_z + 0.15), 0.026, 0.034, "steel", bevel=0.005)
    mb.add_cylinder((bl_x + 0.175, bl_y - 0.18, bl_z + 0.15), (bl_x + 0.215, bl_y - 0.18, bl_z + 0.15), 0.020, 0.020, 10, "steel")
    add_lathe_profile(mb, (bl_x + 0.20, bl_y - 0.18, bl_z + 0.15), [
        (0.015, 0.0), (0.024, 0.022), (0.026, 0.065), (0.021, 0.105), (0.025, 0.132), (0.016, 0.145),
    ], 14, "fine_wood", axis="X", cap_bottom=True, cap_top=True)
    p_ts, p_te = add_pipe_elbow_90(mb, (bl_x, bl_y, flz + 0.56), (0, 0, -1), (-1, 0, 0), 0.052, 0.085, "forge_iron", bend_segs=8, ring_segs=14)
    mb.add_cylinder((bl_x, bl_y, bl_z - 0.18), p_ts, 0.052, 0.052, 14, "forge_iron")
    mb.add_cylinder(p_te, (fx + 0.72, bl_y, flz + 0.56), 0.052, 0.052, 14, "forge_iron")
    add_pipe_saddle_flange(mb, (fx + 0.79, bl_y, flz + 0.56), "X", 0.052, mat_key="forge_iron", n_bolts=6)

    mb.add_beam((fx + 0.90, fy + 0.28, flz + 0.12), (fx + 0.80, fy + 0.34, flz + 1.18), 0.026, 0.026, "fine_wood", bevel=0.0)
    mb.add_box((fx + 0.92, fy + 0.27, flz + 0.13), (0.016, 0.20, 0.24), "forge_iron", rot_deg=(0, -10, 12), bevel=0.004)

    # Axis-Aligned Riveted Sheet-Iron Pyramidal Smoke Hood
    hx, hy = fx + 0.06, fy - 0.04; z_bot = flz + 1.88; z_top = flz + 3.04; hb = 0.72; ht = 0.27; thk = 0.026
    mi_hood = mb._mat_idx("forge_iron")
    pts_out_b = [(hx - hb, hy - hb, z_bot), (hx + hb, hy - hb, z_bot), (hx + hb, hy + hb, z_bot), (hx - hb, hy + hb, z_bot)]
    pts_out_t = [(hx - ht, hy - ht, z_top), (hx + ht, hy - ht, z_top), (hx + ht, hy + ht, z_top), (hx - ht, hy + ht, z_top)]
    pts_in_b  = [(hx - hb + thk, hy - hb + thk, z_bot), (hx + hb - thk, hy - hb + thk, z_bot), (hx + hb - thk, hy + hb - thk, z_bot), (hx - hb + thk, hy + hb - thk, z_bot)]
    pts_in_t  = [(hx - ht + thk, hy - ht + thk, z_top), (hx + ht - thk, hy - ht + thk, z_top), (hx + ht - thk, hy + ht - thk, z_top), (hx - ht + thk, hy + ht - thk, z_top)]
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
    mb.add_box((hx, hy - hb, z_bot + 0.03), (hb * 2.0 + 0.06, 0.055, 0.09), "forge_iron", bevel=0.008)
    mb.add_box((hx, hy + hb, z_bot + 0.03), (hb * 2.0 + 0.06, 0.055, 0.09), "forge_iron", bevel=0.008)
    mb.add_box((hx - hb, hy, z_bot + 0.03), (0.055, hb * 2.0 + 0.06, 0.09), "forge_iron", bevel=0.008)
    mb.add_box((hx + hb, hy, z_bot + 0.03), (0.055, hb * 2.0 + 0.06, 0.09), "forge_iron", bevel=0.008)
    add_rivet_row(mb, (hx + hb + 0.028, hy - hb + 0.06, z_bot + 0.03), (hx + hb + 0.028, hy + hb - 0.06, z_bot + 0.03), (1, 0, 0), 10, 0.012, "iron")
    add_rivet_row(mb, (hx - hb + 0.06, hy - hb - 0.028, z_bot + 0.03), (hx + hb - 0.06, hy - hb - 0.028, z_bot + 0.03), (0, -1, 0), 10, 0.012, "iron")
    for i in range(4):
        p_b, p_t = pts_out_b[i], pts_out_t[i]
        mb.add_beam(p_b, p_t, 0.065, 0.065, "iron", bevel=0.008)
        add_rivet_row(mb, p_b, p_t, tuple(Vector((p_b[0] - hx, p_b[1] - hy, 0.35)).normalized()), 7, 0.011, "steel")
    mb.add_box((hx, hy, z_top + 0.14), (ht * 2.15, ht * 2.15, 0.28), "forge_iron", bevel=0.012)
    mb.add_cylinder((hx - 0.10, hy, z_top + 0.16), (-3.05, 4.02, z_top + 0.16), 0.27, 0.27, 20, "forge_iron")
    mb.add_bolted_pipe_flange((-2.82, 4.04, z_top + 0.16), "X", 0.27, 0.38, 0.06, 10)
    mb.add_beam((-2.85, hy - hb + 0.06, 4.30), (hx + hb + 0.15, hy - hb + 0.06, 4.30), 0.16, 0.18, "timber")
    mb.add_beam((-2.85, hy + hb - 0.06, 4.30), (hx + hb + 0.15, hy + hb - 0.06, 4.30), 0.16, 0.18, "timber")
    for dy_r in (-hb + 0.06, +hb - 0.06):
        rx_r = hx + hb - 0.04
        mb.add_cylinder((rx_r, hy + dy_r, z_bot + 0.04), (rx_r, hy + dy_r, 4.24), 0.018, 0.018, 10, "iron")
        mb.add_box((rx_r, hy + dy_r, 4.21), (0.09, 0.09, 0.07), "iron", bevel=0.006)
        mb.add_box((rx_r, hy + dy_r, z_bot + 0.08), (0.07, 0.07, 0.06), "iron", bevel=0.005)

    # Heavy Iron-Banded Quench Water Trough beside Forge (X=-0.38, Y=+4.58)
    qx, qy = -0.38, 4.58
    mb.add_box((qx, qy, flz + 0.36), (0.94, 0.56, 0.72), "timber", bevel=0.012)
    mb.add_box((qx, qy, flz + 0.68), (0.80, 0.42, 0.05), "water")
    for bz in (flz + 0.14, flz + 0.58):
        mb.add_box((qx, qy, bz), (0.98, 0.60, 0.055), "forge_iron", bevel=0.006)
        add_rivet_row(mb, (qx - 0.42, qy - 0.305, bz), (qx + 0.42, qy - 0.305, bz), (0, -1, 0), 6, 0.009, "steel")

    # Zero-Clip Blacksmith Billet & Tool Stand
    tx, ty = -2.22, 2.90; st_top = flz + 0.8125
    mb.add_box((tx, ty, flz + 0.78), (0.54, 0.78, 0.065), "fine_wood", bevel=0.01)
    mb.add_box((tx, ty, flz + 0.22), (0.46, 0.70, 0.045), "fine_wood", bevel=0.008)
    mb.add_box((tx, ty - 0.32, flz + 0.71), (0.42, 0.04, 0.08), "timber")
    mb.add_box((tx, ty + 0.32, flz + 0.71), (0.42, 0.04, 0.08), "timber")
    for dx in (-0.21, +0.21):
        for dy in (-0.32, +0.32):
            mb.add_box((tx + dx, ty + dy, flz + 0.39), (0.075, 0.075, 0.75), "timber", bevel=0.008)
            mb.add_box((tx + dx, ty + dy, flz + 0.72), (0.092, 0.092, 0.065), "forge_iron", bevel=0.005)
    for bi in range(3):
        mb.add_box((tx - 0.01, ty - 0.26 + bi * 0.105, st_top + 0.024), (0.40, 0.076, 0.048), "steel", bevel=0.010)
    for bi in range(2):
        mb.add_box((tx - 0.01, ty - 0.208 + bi * 0.105, st_top + 0.072), (0.39, 0.072, 0.048), "steel", bevel=0.010)
    mb.add_box((tx - 0.01, ty - 0.155, st_top + 0.050), (0.045, 0.30, 0.102), "forge_iron", bevel=0.004)
    hy_h = ty + 0.19; hx_h = tx + 0.13
    add_lathe_profile(mb, (tx - 0.18, hy_h, st_top + 0.022), [
        (0.013, 0.0), (0.019, 0.04), (0.018, 0.14), (0.014, 0.24), (0.016, 0.31), (0.015, 0.36),
    ], 12, "fine_wood", axis="X", cap_bottom=True, cap_top=True)
    mb.add_box((hx_h, hy_h, st_top + 0.042), (0.068, 0.145, 0.068), "forge_iron", bevel=0.014)
    mb.add_box((hx_h, hy_h + 0.088, st_top + 0.042), (0.056, 0.032, 0.052), "steel", bevel=0.008)
    mb.add_box((hx_h, hy_h - 0.088, st_top + 0.042), (0.056, 0.036, 0.022), "steel", bevel=0.006)
    mb.add_cylinder((hx_h - 0.042, hy_h, st_top + 0.022), (hx_h + 0.042, hy_h, st_top + 0.022), 0.022, 0.022, 10, "steel")
    ty_t = ty + 0.31
    mb.add_beam((tx - 0.21, ty_t - 0.022, st_top + 0.010), (tx + 0.05, ty_t, st_top + 0.010), 0.014, 0.010, "forge_iron", bevel=0.002)
    mb.add_beam((tx - 0.21, ty_t + 0.022, st_top + 0.010), (tx + 0.05, ty_t, st_top + 0.010), 0.014, 0.010, "forge_iron", bevel=0.002)
    mb.add_cylinder((tx + 0.05, ty_t, st_top + 0.002), (tx + 0.05, ty_t, st_top + 0.024), 0.014, 0.014, 10, "steel")
    mb.add_beam((tx + 0.05, ty_t, st_top + 0.010), (tx + 0.19, ty_t - 0.018, st_top + 0.010), 0.016, 0.014, "steel", bevel=0.002)
    mb.add_beam((tx + 0.05, ty_t, st_top + 0.010), (tx + 0.19, ty_t + 0.018, st_top + 0.010), 0.016, 0.014, "steel", bevel=0.002)
    mb.add_box((tx, ty, flz + 0.265), (0.36, 0.52, 0.045), "forge_iron", bevel=0.006)
    mb.add_box((tx, ty - 0.08, flz + 0.295), (0.32, 0.06, 0.020), "steel", rot_deg=(0, 0, 6), bevel=0.004)
    mb.add_box((tx, ty + 0.09, flz + 0.295), (0.32, 0.06, 0.020), "steel", rot_deg=(0, 0, -5), bevel=0.004)


# ---------------------------------------------------------------------------
# 2. HERO CHIEF ENGINEER'S DRAFTING & INSPECTION DESK (RELOCATED TO MAIN HALL BACK WALL X=+2.05, Y=+4.46!)
# ---------------------------------------------------------------------------
def build_hero_engineer_drafting_desk_mainhall(mb: Any, flz: float = 0.12) -> tuple[float, float, float]:
    """Relocated into the Main Workshop Hall back-wall window bay (where the Lathe stood in Image 3!),
    facing -Y toward the newly centered Metal Lathe. Fixes ALL 4 Image-1 red-circle defects!
    Returns the exact world position of the desk oil lantern flame for its warm practical point light."""
    dx_e, dy_e = +2.05, +4.46   # X in [+1.17, +2.93], Y in [+4.06, +4.86] (+12cm clear of back +Y stone plinth!)
    dk_h = 0.92
    dk_top = flz + dk_h + 0.035  # exact top surface Z = 1.075m!

    # 1. Refined Oiled Fine-Walnut Desk Carpentry (length 1.76m along X, depth 0.80m along Y, front faces -Y!)
    mb.add_box((dx_e, dy_e, flz + dk_h), (1.76, 0.80, 0.07), "fine_wood", bevel=0.012)
    mb.add_box((dx_e, dy_e - 0.402, flz + dk_h), (1.76, 0.014, 0.055), "forge_iron", bevel=0.003)  # front steel work-edge bar!
    mb.add_box((dx_e, dy_e + 0.01, flz + dk_h - 0.115), (1.60, 0.70, 0.16), "fine_wood", bevel=0.008)
    for dr_x in (dx_e - 0.39, dx_e + 0.39):
        mb.add_box((dr_x, dy_e - 0.348, flz + dk_h - 0.115), (0.70, 0.022, 0.125), "fine_wood", bevel=0.006)
        mb.add_box((dr_x, dy_e - 0.364, flz + dk_h - 0.115), (0.085, 0.018, 0.028), "brass", bevel=0.005)
        mb.add_box((dr_x + 0.24, dy_e - 0.362, flz + dk_h - 0.115), (0.024, 0.008, 0.042), "brass", bevel=0.002)
    mb.add_box((dx_e, dy_e, flz + 0.22), (1.58, 0.68, 0.045), "fine_wood", bevel=0.008)
    for ox in (-0.79, +0.79):
        for oy in (-0.33, +0.33):
            mb.add_box((dx_e + ox, dy_e + oy, flz + dk_h * 0.49), (0.085, 0.085, dk_h - 0.02), "timber", bevel=0.008)
            mb.add_box((dx_e + ox, dy_e + oy, flz + 0.04), (0.095, 0.095, 0.08), "forge_iron", bevel=0.005)

    # 2. Sloped Walnut Drafting Lectern (left side of desk, sloping +12 deg down toward -Y operator!)
    # Rotate +12 deg around X -> normal n = (0, -sin 12, cos 12), down-slope tangent t = (0, -cos 12, -sin 12)
    lx_d, ly_d = dx_e - 0.36, dy_e + 0.04
    ang_r = math.radians(12.0)
    ny_b, nz_b = -math.sin(ang_r), math.cos(ang_r)
    ty_b, tz_b = -math.cos(ang_r), -math.sin(ang_r)
    lec_c = Vector((lx_d, ly_d, dk_top + 0.068))
    def on_lectern(du_x: float, dv_slope: float, dh_norm: float) -> tuple[float, float, float]:
        return (lec_c.x + du_x,
                lec_c.y + dv_slope * ty_b + dh_norm * ny_b,
                lec_c.z + dv_slope * tz_b + dh_norm * nz_b)
    mb.add_box(tuple(lec_c), (0.74, 0.56, 0.05), "fine_wood", rot_deg=(12, 0, 0), bevel=0.008)
    for sx_w in (-0.30, +0.30):
        mb.add_box((lx_d + sx_w, ly_d + 0.22, dk_top + 0.055), (0.045, 0.08, 0.11), "timber", bevel=0.005)
    mb.add_box(on_lectern(0.0, +0.268, +0.035), (0.74, 0.024, 0.032), "timber", rot_deg=(12, 0, 0), bevel=0.004)
    # 2K Steam Drop-Hammer Schematic 100% FLUSH on sloped board!
    add_uv_quad_panel(mb, on_lectern(0.0, -0.01, +0.029), 0.62, 0.48, "+Z", "blueprint_steam", rot_deg=(12, 0, 0))
    # RED CIRCLE B FIX: Machined Hexagonal Knurled Brass Drafting Weight (100% tilted +12 deg flush on blueprint!) + Hinged Brass Compass + T-Square!
    pw_pt = on_lectern(-0.22, -0.15, +0.030)
    add_lathe_profile(mb, pw_pt, [
        (0.038, 0.0), (0.038, 0.015), (0.033, 0.019), (0.028, 0.024),
        (0.014, 0.028), (0.013, 0.036), (0.019, 0.042), (0.017, 0.048), (0.008, 0.051),
    ], 6, "brass", rot_deg=(12, 0, 0))
    add_lathe_profile(mb, on_lectern(-0.22, -0.15, +0.045), [(0.031, 0.0), (0.034, 0.004), (0.031, 0.008)], 18, "copper", rot_deg=(12, 0, 0), cap_bottom=False, cap_top=False)
    # Brass Drafting T-Square & Hinged Compass lying flush on right edge of blueprint!
    mb.add_box(on_lectern(+0.20, +0.03, +0.034), (0.026, 0.42, 0.007), "brass", rot_deg=(12, 0, 0))
    mb.add_box(on_lectern(+0.20, -0.17, +0.037), (0.15, 0.028, 0.012), "timber", rot_deg=(12, 0, 0))
    # Hinged Brass Drafting Dividers/Compass next to T-square!
    mb.add_cylinder(on_lectern(+0.06, -0.14, +0.030), on_lectern(+0.06, -0.14, +0.042), 0.012, 0.012, 10, "brass")
    mb.add_beam(on_lectern(+0.06, -0.14, +0.035), on_lectern(+0.01, +0.04, +0.033), 0.008, 0.006, "brass", bevel=0.0)
    mb.add_beam(on_lectern(+0.06, -0.14, +0.035), on_lectern(+0.11, +0.04, +0.033), 0.008, 0.006, "brass", bevel=0.0)

    # 3. RED CIRCLE C FIX: Detailed Open Leather-Bound Engineering Ledger + Faceted Inkwell Tray + Turned Ebony Dip-Pen + HOLLOW Rolled Parchment Scrolls!
    bk_x, bk_y = dx_e + 0.24, dy_e - 0.04
    mb.add_box((bk_x, bk_y, dk_top + 0.009), (0.42, 0.30, 0.014), "leather", rot_deg=(0, 0, 5), bevel=0.004)
    mb.add_cylinder((bk_x, bk_y - 0.145, dk_top + 0.010), (bk_x, bk_y + 0.145, dk_top + 0.010), 0.011, 0.011, 10, "leather")  # bound book spine rib!
    # Layered arched parchment page blocks + brass ribbon bookmark!
    mb.add_box((bk_x - 0.095, bk_y, dk_top + 0.022), (0.18, 0.27, 0.018), "parchment", rot_deg=(0, +4, 5), bevel=0.004)
    mb.add_box((bk_x + 0.095, bk_y, dk_top + 0.022), (0.18, 0.27, 0.018), "parchment", rot_deg=(0, -4, 5), bevel=0.004)
    mb.add_box((bk_x + 0.05, bk_y - 0.14, dk_top + 0.014), (0.012, 0.08, 0.003), "copper", rot_deg=(0, 0, -14))  # bookmark tail
    # Stepped Cast-Brass Inkstand Tray + Octagonal Faceted Amber Glass Inkwell + Turned Tapered Ebony Dip-Pen w/ Brass Nib!
    ix_i, iy_i = dx_e + 0.28, dy_e + 0.22
    mb.add_box((ix_i, iy_i, dk_top + 0.008), (0.20, 0.11, 0.014), "brass", bevel=0.004)  # cast-brass desk inkstand tray!
    add_lathe_profile(mb, (ix_i - 0.045, iy_i, dk_top + 0.014), [(0.032, 0.0), (0.034, 0.030), (0.022, 0.044), (0.018, 0.052)], 8, "iron")  # dark faceted ink bottle!
    add_lathe_profile(mb, (ix_i - 0.045, iy_i, dk_top + 0.062), [(0.021, 0.0), (0.022, 0.010), (0.015, 0.014)], 14, "brass")  # brass collar
    mb.add_box((ix_i - 0.068, iy_i, dk_top + 0.084), (0.008, 0.034, 0.026), "brass", rot_deg=(0, -25, 0), bevel=0.002)  # flip-open brass inkwell lid!
    # Lathe-turned tapered ebony/walnut dip-pen resting HORIZONTALLY across the brass pen-rest groove on the tray (ZERO awkward floating stick!)
    add_lathe_profile(mb, (ix_i - 0.08, iy_i - 0.032, dk_top + 0.022), [
        (0.002, 0.0), (0.006, 0.04), (0.008, 0.10), (0.007, 0.16), (0.003, 0.19),
    ], 10, "fine_wood", axis="X")
    add_lathe_profile(mb, (ix_i + 0.105, iy_i - 0.032, dk_top + 0.022), [(0.006, 0.0), (0.004, 0.018), (0.001, 0.034)], 8, "brass", axis="X")  # gleaming brass pen nib!

    # HOLLOW Thin-Walled Rolled Aged-Parchment Blueprint Scrolls tied with leather cords & brass clasp rings!
    for sc_x, sc_y, sc_z, sc_yaw in [(dx_e + 0.56, dy_e + 0.24, 0.028, -8), (dx_e + 0.64, dy_e + 0.22, 0.028, -4), (dx_e + 0.60, dy_e + 0.23, 0.078, -6)]:
        # Thin-walled hollow parchment cylinder (outer r=0.028, inner hollow bore r=0.021!)
        add_lathe_profile(mb, (sc_x, sc_y - 0.14, dk_top + sc_z), [
            (0.028, 0.0), (0.028, 0.28), (0.021, 0.28), (0.021, 0.0), (0.028, 0.0),
        ], 16, "parchment", axis="Y", rot_deg=(0, 0, sc_yaw), cap_bottom=False, cap_top=False)
        mb.add_torus_ring((sc_x, sc_y, dk_top + sc_z), "Y", 0.029, 0.0045, 14, 6, "leather")  # tied leather band!
        mb.add_box((sc_x, sc_y, dk_top + sc_z + 0.030), (0.012, 0.014, 0.008), "brass")       # tiny brass clasp!

    # 4. RED CIRCLE D FIX: Museum-Grade Transparent-Glass Victorian Brass Oil Lantern (front-right corner of desk!)
    ln_x, ln_y, ln_z = dx_e + 0.68, dy_e - 0.14, dk_top
    add_hero_brass_lantern(mb, ln_x, ln_y, ln_z)

    # 5. Stocked Lower Shelf of Engineer's Desk (Riveted Parts Crate + Stacked Copper Gaskets + Brass Oiler + Heavy Wrench)
    sh_z = flz + 0.245
    add_framed_crate(mb, dx_e - 0.42, dy_e, sh_z, 0.56, 0.48, 0.36, yaw=6.0)
    for gi in range(3):
        mb.add_torus_ring((dx_e + 0.22, dy_e - 0.06, sh_z + 0.02 + gi * 0.028), "Z", 0.11, 0.016, 18, 8, "copper")
    add_lathe_profile(mb, (dx_e + 0.56, dy_e - 0.12, sh_z), [(0.05, 0.0), (0.048, 0.06), (0.02, 0.095), (0.006, 0.21)], 14, "brass")
    mb.add_beam((dx_e + 0.38, dy_e + 0.12, sh_z + 0.015), (dx_e + 0.62, dy_e - 0.14, sh_z + 0.015), 0.036, 0.016, "forge_iron", bevel=0.003)

    # 6. RED CIRCLE A FIX: Wall Glazed Blueprint Notice Board + PHYSICALLY HOOKED Brass Valve Tags & Antique Keys!
    # Mounted cleanly on the wide solid red-brick pier RIGHT BESIDE the desk (X=+3.15, Y=+4.99, between +1.85 and +4.45 windows!)
    wx_p, wy_p = +3.15, +4.99
    mb.add_box((wx_p, wy_p, flz + 1.88), (0.74, 0.032, 0.58), "fine_wood", bevel=0.008)
    add_uv_quad_panel(mb, (wx_p, wy_p - 0.022, flz + 1.88), 0.64, 0.48, "-Y", "blueprint_gun")
    # Cast-iron key/tag bar bolted to brick wall (Z=flz+1.44) with 3 curved brass hooks + split-rings looped OVER each peg + stamped valve tags & antique keys!
    rz_bar = flz + 1.44
    mb.add_box((wx_p, wy_p - 0.016, rz_bar), (0.64, 0.028, 0.062), "forge_iron", bevel=0.005)
    for tx_k in (wx_p - 0.20, wx_p, wx_p + 0.20):
        # Brass wall peg + upturned hook tip
        mb.add_cylinder((tx_k, wy_p - 0.020, rz_bar), (tx_k, wy_p - 0.068, rz_bar), 0.008, 0.007, 8, "brass")
        mb.add_cylinder((tx_k, wy_p - 0.066, rz_bar), (tx_k, wy_p - 0.072, rz_bar + 0.016), 0.007, 0.006, 8, "brass")
        # Brass split-ring physically LOOPED OVER the wall peg (center at rz_bar - 0.012, radius 0.018 -> top passes cleanly OVER peg!)
        mb.add_torus_ring((tx_k, wy_p - 0.052, rz_bar - 0.014), "Y", 0.017, 0.0038, 14, 6, "brass")
        # Connecting brass wire bail link from split-ring bottom straight into the stamped valve tag grommet!
        mb.add_cylinder((tx_k, wy_p - 0.052, rz_bar - 0.028), (tx_k, wy_p - 0.052, rz_bar - 0.048), 0.0035, 0.0035, 6, "brass")
        # Stamped circular brass boiler valve tag with raised outer rim (0mm gap!)
        mb.add_cylinder((tx_k, wy_p - 0.056, rz_bar - 0.074), (tx_k, wy_p - 0.048, rz_bar - 0.074), 0.028, 0.028, 16, "brass")
        mb.add_torus_ring((tx_k, wy_p - 0.052, rz_bar - 0.074), "Y", 0.027, 0.004, 16, 6, "copper")
        # Antique brass workshop key hanging right beside tag from the SAME split-ring!
        mb.add_cylinder((tx_k + 0.018, wy_p - 0.052, rz_bar - 0.030), (tx_k + 0.022, wy_p - 0.052, rz_bar - 0.115), 0.0045, 0.0045, 8, "iron")
        mb.add_box((tx_k + 0.030, wy_p - 0.052, rz_bar - 0.105), (0.018, 0.006, 0.018), "iron")  # key bit teeth

    # Turned Draftsman's Stool tucked cleanly in front of the desk!
    add_hero_stool(mb, dx_e - 0.25, dy_e - 0.84, flz)
    return (ln_x, ln_y, ln_z + 0.18)


# ---------------------------------------------------------------------------
# 3. HERO GUNSMITH & COMPONENT ASSEMBLY WORKBENCH
# ---------------------------------------------------------------------------
def build_hero_gunsmith_bench(mb: Any, flz: float = 0.12) -> None:
    bx, by = 5.68, 3.10; bw, bd, bh = 0.92, 3.20, 0.92; top_z = flz + bh + 0.045
    mb.add_box((bx, by, flz + bh), (bw, bd, 0.09), "fine_wood", bevel=0.012)
    mb.add_box((bx - bw * 0.5 - 0.008, by, flz + bh), (0.018, bd + 0.01, 0.07), "forge_iron", bevel=0.004)
    mb.add_box((bx, by, flz + 0.24), (bw - 0.12, bd - 0.14, 0.05), "fine_wood", bevel=0.008)
    for dx in (-0.38, +0.38):
        for dy in (-1.48, 0.0, +1.48):
            mb.add_box((bx + dx, by + dy, flz + bh * 0.49), (0.10, 0.10, bh - 0.02), "timber", bevel=0.01)
            mb.add_box((bx + dx, by + dy, flz + bh - 0.09), (0.12, 0.12, 0.08), "forge_iron")
    mb.add_box((bx - 0.38, by, flz + bh - 0.11), (0.04, bd - 0.20, 0.10), "timber")
    mb.add_box((bx + 0.38, by, flz + bh - 0.11), (0.04, bd - 0.20, 0.10), "timber")
    add_framed_crate(mb, bx, by - 0.85, flz + 0.265, 0.56, 0.62, 0.44, yaw=4.0)
    add_spur_gear(mb, (bx - 0.08, by + 0.45, flz + 0.295), 0.16, 0.045, 16, "forge_iron", "Z")
    add_spur_gear(mb, (bx + 0.04, by + 0.72, flz + 0.295), 0.12, 0.040, 12, "brass", "Z")
    add_spur_gear(mb, (bx - 0.02, by + 0.56, flz + 0.340), 0.11, 0.038, 12, "steel", "Z")

    vx, vy = bx - 0.32, by - 1.12
    mb.add_cylinder((vx, vy, top_z), (vx, vy, top_z + 0.028), 0.115, 0.105, 18, "forge_iron")
    for ba in (45, 135, 225, 315):
        ar = math.radians(ba)
        mb.add_cylinder((vx + math.cos(ar) * 0.088, vy + math.sin(ar) * 0.088, top_z + 0.024),
                        (vx + math.cos(ar) * 0.088, vy + math.sin(ar) * 0.088, top_z + 0.044), 0.012, 0.012, 6, "steel")
    mb.add_box((vx + 0.04, vy, top_z + 0.095), (0.14, 0.13, 0.12), "forge_iron", bevel=0.015)
    mb.add_box((vx + 0.12, vy, top_z + 0.115), (0.08, 0.09, 0.05), "steel", bevel=0.01)
    mb.add_box((vx - 0.02, vy, top_z + 0.165), (0.048, 0.16, 0.09), "forge_iron", bevel=0.01)
    mb.add_box((vx - 0.044, vy, top_z + 0.175), (0.014, 0.155, 0.042), "steel", bevel=0.003)
    mb.add_box((vx - 0.08, vy, top_z + 0.085), (0.16, 0.075, 0.068), "steel", bevel=0.008)
    mb.add_box((vx - 0.125, vy, top_z + 0.160), (0.052, 0.16, 0.10), "forge_iron", bevel=0.012)
    mb.add_box((vx - 0.098, vy, top_z + 0.175), (0.014, 0.155, 0.042), "steel", bevel=0.003)
    mb.add_cylinder((vx - 0.15, vy, top_z + 0.085), (vx - 0.21, vy, top_z + 0.085), 0.026, 0.022, 12, "steel")
    mb.add_cylinder((vx - 0.195, vy - 0.16, top_z + 0.085), (vx - 0.195, vy + 0.16, top_z + 0.085), 0.010, 0.010, 10, "steel")
    for dy_b in (-0.165, +0.165):
        add_lathe_profile(mb, (vx - 0.195, vy + dy_b, top_z + 0.085), [(0.002, -0.018), (0.018, -0.01), (0.018, 0.01), (0.002, 0.018)], 10, "steel")

    ax, ay = bx - 0.08, by + 0.12
    mb.add_box((ax, ay, top_z + 0.012), (0.34, 0.46, 0.024), "forge_iron", bevel=0.004)
    mb.add_box((ax - 0.16, ay, top_z + 0.055), (0.018, 0.46, 0.09), "forge_iron", bevel=0.003)
    mb.add_box((ax + 0.16, ay, top_z + 0.055), (0.018, 0.46, 0.09), "forge_iron", bevel=0.003)
    mb.add_box((ax, ay - 0.22, top_z + 0.055), (0.34, 0.018, 0.09), "forge_iron", bevel=0.003)
    mb.add_box((ax, ay + 0.22, top_z + 0.055), (0.34, 0.018, 0.09), "forge_iron", bevel=0.003)
    mb.add_box((ax, ay - 0.02, top_z + 0.052), (0.31, 0.012, 0.075), "iron")
    mb.add_box((ax, ay + 0.10, top_z + 0.052), (0.012, 0.22, 0.075), "iron")
    mb.add_box((ax + 0.19, ay, top_z + 0.265), (0.016, 0.46, 0.34), "forge_iron", rot_deg=(0, -12, 0), bevel=0.004)
    mb.add_box((ax - 0.172, ay, top_z + 0.06), (0.014, 0.06, 0.045), "brass")
    add_spur_gear(mb, (ax - 0.06, ay - 0.13, top_z + 0.042), 0.055, 0.022, 12, "brass", "Z")
    add_spur_gear(mb, (ax + 0.05, ay - 0.11, top_z + 0.044), 0.042, 0.024, 10, "steel", "Z")
    mb.add_box((ax - 0.06, ay + 0.10, top_z + 0.050), (0.08, 0.18, 0.048), "steel", bevel=0.006)
    for sp_k in range(5):
        mb.add_torus_ring((ax + 0.07, ay + 0.06 + sp_k * 0.024, top_z + 0.045), "Y", 0.020, 0.005, 12, 6, "steel")

    cx_m, cy_m = bx + 0.16, by + 1.04
    mb.add_box((cx_m, cy_m, top_z + 0.25), (0.40, 0.94, 0.50), "fine_wood", bevel=0.010)
    mb.add_box((cx_m, cy_m, top_z + 0.505), (0.43, 0.98, 0.028), "fine_wood", bevel=0.008)
    mb.add_box((cx_m - 0.20, cy_m, top_z + 0.015), (0.02, 0.94, 0.03), "forge_iron")
    for r in range(3):
        for c_i in range(4):
            dy_c = cy_m - 0.34 + c_i * 0.226; dz_c = top_z + 0.10 + r * 0.148
            mb.add_box((cx_m - 0.202, dy_c, dz_c), (0.022, 0.195, 0.118), "fine_wood", bevel=0.006)
            mb.add_box((cx_m - 0.215, dy_c, dz_c + 0.026), (0.008, 0.068, 0.032), "brass", bevel=0.002)
            mb.add_box((cx_m - 0.218, dy_c, dz_c - 0.022), (0.016, 0.056, 0.020), "brass", bevel=0.005)

    for ox, oy, sc_o, mat_o in [(bx - 0.14, by - 0.44, 1.0, "brass"), (bx - 0.04, by - 0.25, 0.82, "copper")]:
        add_lathe_profile(mb, (ox, oy, top_z), [
            (0.052 * sc_o, 0.0), (0.056 * sc_o, 0.015 * sc_o), (0.048 * sc_o, 0.065 * sc_o),
            (0.020 * sc_o, 0.095 * sc_o), (0.022 * sc_o, 0.112 * sc_o), (0.010 * sc_o, 0.125 * sc_o),
            (0.005 * sc_o, 0.225 * sc_o),
        ], 16, mat_o)
        mb.add_torus_ring((ox + 0.042 * sc_o, oy, top_z + 0.055 * sc_o), "Y", 0.024 * sc_o, 0.005 * sc_o, 12, 6, mat_o)
    mb.add_beam((bx - 0.18, by - 0.82, top_z + 0.008), (bx + 0.08, by - 0.72, top_z + 0.008), 0.024, 0.010, "steel", bevel=0.002)
    mb.add_torus_ring((bx - 0.19, by - 0.825, top_z + 0.008), "Z", 0.024, 0.007, 12, 6, "steel")
    mb.add_cylinder((bx - 0.10, by - 0.62, top_z + 0.015), (bx + 0.02, by - 0.56, top_z + 0.015), 0.016, 0.013, 10, "fine_wood")
    mb.add_cylinder((bx + 0.02, by - 0.56, top_z + 0.015), (bx + 0.16, by - 0.49, top_z + 0.015), 0.005, 0.005, 8, "steel")

    px_board = bx + 0.42
    mb.add_box((px_board, by, top_z + 0.50), (0.055, 3.12, 0.94), "fine_wood", bevel=0.01)
    mb.add_box((px_board - 0.02, by, top_z + 0.96), (0.05, 3.16, 0.05), "timber", bevel=0.008)
    mb.add_box((px_board - 0.02, by, top_z + 0.04), (0.05, 3.16, 0.05), "timber", bevel=0.008)
    mb.add_box((px_board - 0.045, by - 0.95, top_z + 0.72), (0.024, 1.05, 0.032), "forge_iron", bevel=0.004)
    for wy_t, wlen in [(by - 1.32, 0.34), (by - 1.20, 0.28), (by - 1.09, 0.22)]:
        mb.add_cylinder((px_board - 0.055, wy_t, top_z + 0.72), (px_board - 0.02, wy_t, top_z + 0.72), 0.007, 0.007, 6, "iron")
        mb.add_box((px_board - 0.052, wy_t, top_z + 0.70 - wlen * 0.5), (0.012, 0.022, wlen), "steel", bevel=0.003)
        mb.add_torus_ring((px_board - 0.052, wy_t, top_z + 0.70), "X", 0.024, 0.006, 10, 6, "steel")
        mb.add_torus_ring((px_board - 0.052, wy_t, top_z + 0.70 - wlen), "X", 0.020, 0.006, 10, 6, "steel")
    hy_t = by - 0.92
    mb.add_box((px_board - 0.055, hy_t, top_z + 0.72), (0.036, 0.13, 0.042), "forge_iron", bevel=0.008)
    mb.add_cylinder((px_board - 0.055, hy_t, top_z + 0.72), (px_board - 0.055, hy_t, top_z + 0.36), 0.015, 0.018, 10, "fine_wood")
    for fy_t in (by - 0.74, by - 0.64):
        mb.add_cylinder((px_board - 0.052, fy_t, top_z + 0.72), (px_board - 0.052, fy_t, top_z + 0.60), 0.016, 0.012, 10, "fine_wood")
        mb.add_box((px_board - 0.052, fy_t, top_z + 0.46), (0.008, 0.022, 0.28), "steel", bevel=0.002)
    mb.add_beam((px_board - 0.052, by - 0.50, top_z + 0.72), (px_board - 0.052, by - 0.56, top_z + 0.44), 0.012, 0.008, "brass", bevel=0.0)
    mb.add_beam((px_board - 0.052, by - 0.50, top_z + 0.72), (px_board - 0.052, by - 0.44, top_z + 0.44), 0.012, 0.008, "brass", bevel=0.0)

    for bpy_c, bpz_c, bpw, bph, bp_mat in [
        (by + 0.02, top_z + 0.54, 0.68, 0.58, "blueprint_gun"),
        (by + 0.98, top_z + 0.74, 0.52, 0.36, "blueprint_steam"),
    ]:
        mb.add_box((px_board - 0.030, bpy_c, bpz_c), (0.006, bpw + 0.02, bph + 0.02), "timber")
        add_uv_quad_panel(mb, (px_board - 0.035, bpy_c, bpz_c), bpw, bph, "-X", bp_mat)
        for sy_p in (-bph * 0.44, +bph * 0.44):
            for sx_p in (-bpw * 0.44, +bpw * 0.44):
                mb.add_cylinder((px_board - 0.044, bpy_c + sx_p, bpz_c + sy_p),
                                (px_board - 0.032, bpy_c + sx_p, bpz_c + sy_p), 0.011, 0.006, 8, "brass")


# ---------------------------------------------------------------------------
# 4. HERO CEILING-ANCHORED INDUSTRIAL PENDANT LAMPS + CONTINUOUS IRON CONDUIT SYSTEM
# ---------------------------------------------------------------------------
def add_hero_pendant_lamp(mb: Any, x: float, y: float, z_shade: float, z_beam_bot: float) -> None:
    mb.add_cylinder((x, y, z_beam_bot - 0.055), (x, y, z_beam_bot + 0.01), 0.075, 0.075, 14, "forge_iron")
    mb.add_box((x, y, z_beam_bot - 0.012), (0.20, 0.06, 0.022), "forge_iron", bevel=0.004)
    z_neck_top = z_shade + 0.22
    mb.add_cylinder((x, y, z_neck_top), (x, y, z_beam_bot - 0.045), 0.014, 0.014, 10, "forge_iron")
    add_lathe_profile(mb, (x, y, z_shade), [(0.038, 0.23), (0.048, 0.20), (0.055, 0.16), (0.036, 0.15)], 16, "brass", cap_bottom=False, cap_top=True)
    add_lathe_profile(mb, (x, y, z_shade), [
        (0.055, 0.165), (0.115, 0.135), (0.215, 0.055), (0.265, 0.008), (0.270, 0.0), (0.258, -0.006), (0.245, 0.005),
        (0.195, 0.052), (0.105, 0.128), (0.050, 0.155),
    ], 24, "enamel", cap_bottom=False, cap_top=False)
    add_lathe_profile(mb, (x, y, z_shade), [(0.018, 0.13), (0.026, 0.095), (0.042, 0.055), (0.038, 0.022), (0.018, 0.002), (0.001, -0.004)], 14, "lamp_bulb", cap_bottom=False, cap_top=False)
    mb.add_torus_ring((x, y, z_shade + 0.025), "Z", 0.062, 0.005, 16, 6, "brass")
    for a_c in (0, 90, 180, 270):
        ar = math.radians(a_c)
        mb.add_beam((x + math.cos(ar) * 0.062, y + math.sin(ar) * 0.062, z_shade + 0.025),
                    (x + math.cos(ar) * 0.052, y + math.sin(ar) * 0.052, z_shade + 0.125), 0.006, 0.006, "brass", bevel=0.0)


def build_hero_lighting_and_conduits(mb: Any) -> None:
    z_truss_bot = 4.21
    # Anchored squarely under actual timber truss tie beams (Y=+0.05 and Y=+2.75), illuminating ALL 4 Main Hall stations!
    for lx, ly, lz in [(-0.85, +0.05, 3.45), (+2.10, +0.05, 3.40), (+2.10, +2.75, 3.35), (+5.25, +2.75, 2.55)]:
        add_hero_pendant_lamp(mb, lx, ly, lz, z_truss_bot)
    for ty in (+0.05, +2.75):
        mb.add_cylinder((-2.75, ty, z_truss_bot - 0.022), (+6.12, ty, z_truss_bot - 0.022), 0.015, 0.015, 10, "forge_iron")
        for clamp_x in (-2.0, 0.0, +2.0, +4.0, +5.8):
            mb.add_box((clamp_x, ty, z_truss_bot - 0.018), (0.04, 0.06, 0.036), "iron")
    zc = z_truss_bot - 0.022
    ps1, pe1 = add_pipe_elbow_90(mb, (+6.16, +2.75, zc), (1, 0, 0), (0, -1, 0), 0.015, 0.045, "forge_iron", bend_segs=6, ring_segs=10)
    mb.add_cylinder((+6.16, -2.10, zc), pe1, 0.015, 0.015, 10, "forge_iron")
    ps2, pe2 = add_pipe_elbow_90(mb, (+2.10, -2.18, zc), (0, -1, 0), (0, 0, -1), 0.015, 0.045, "forge_iron", bend_segs=6, ring_segs=10)
    mb.add_cylinder((+2.10, +0.05, zc), ps2, 0.015, 0.015, 10, "forge_iron")
    mb.add_cylinder((+2.10, -2.18, 1.48), pe2, 0.015, 0.015, 10, "forge_iron")
    mb.add_box((+2.10, -2.16, 1.42), (0.14, 0.07, 0.18), "forge_iron", bevel=0.01)
    mb.add_cylinder((+2.10, -2.12, 1.42), (+2.10, -2.08, 1.42), 0.032, 0.028, 12, "brass")
    mb.add_box((+2.10, -2.075, 1.42), (0.055, 0.018, 0.016), "brass", rot_deg=(0, 35, 0))


# ---------------------------------------------------------------------------
# 5. BOILER HOUSE MAINTENANCE & UTILITY STORAGE ROOM (Steam Accumulator + Heavy 4-Tier Shelving + Reused Assets!)
# ---------------------------------------------------------------------------
def build_hero_maintenance_room(mb: Any) -> list[dict]:
    """Populates the Boiler House interior (X in [-9.64, -5.76], Y in [+0.36, +4.44], floor Z=0.54m) as a packed,
    walkable Maintenance & Utility Storage Room ('维护间与杂物房') reusing existing hero gauges, Direct3D bins, barrels & crates!"""
    flz = 0.54
    ax, ay = -6.75, +3.40

    # --- A. VERTICAL RIVETED STEAM ACCUMULATOR DRUM + TRUE SWEPT-ELBOW PIPING + DUAL MESHY GAUGE SIPHONS ---
    mb.add_cylinder((ax, ay, flz), (ax, ay, flz + 0.14), 0.62, 0.58, 22, "forge_iron")
    add_lathe_profile(mb, (ax, ay, flz + 0.14), [
        (0.50, 0.0), (0.56, 0.14), (0.56, 1.92), (0.52, 2.08), (0.36, 2.22), (0.16, 2.28), (0.16, 2.42),
    ], 24, "forge_iron", cap_bottom=True, cap_top=True)
    for bz in (flz + 0.42, flz + 1.24, flz + 1.98):
        mb.add_cylinder((ax, ay, bz - 0.04), (ax, ay, bz + 0.04), 0.585, 0.585, 24, "iron")
        for ri in range(16):
            ra = 2.0 * math.pi * ri / 16
            mb.add_cylinder((ax + math.cos(ra) * 0.58, ay + math.sin(ra) * 0.58, bz),
                            (ax + math.cos(ra) * 0.60, ay + math.sin(ra) * 0.60, bz), 0.012, 0.008, 6, "steel")
    mb.add_cylinder((ax, ay - 0.54, flz + 0.84), (ax, ay - 0.59, flz + 0.84), 0.19, 0.175, 18, "iron")
    for hi in range(8):
        ha = 2.0 * math.pi * hi / 8
        mb.add_cylinder((ax + math.cos(ha) * 0.155, ay - 0.54, flz + 0.84 + math.sin(ha) * 0.155),
                        (ax + math.cos(ha) * 0.155, ay - 0.61, flz + 0.84 + math.sin(ha) * 0.155), 0.010, 0.010, 6, "steel")

    gauge_mounts = []
    for idx, (gx_o, yaw_g) in enumerate([(-0.21, -6.0), (+0.21, +6.0)]):
        gx = ax + gx_o
        ty_surf = ay - math.sqrt(0.56 * 0.56 - gx_o * gx_o)
        gy_gauge = ay - 0.67; gz_gauge = flz + 1.62
        add_copper_gauge_siphon(mb, (gx, ty_surf, flz + 1.34), (gx, gy_gauge, gz_gauge))
        gauge_mounts.append({"name": f"SM_SW_MeshyPressureGauge_Accum{idx + 1}", "loc": (gx, gy_gauge, gz_gauge), "rot_z_deg": yaw_g, "scale": 0.92})

    mb.add_cylinder((-6.80, 0.30, 2.48), (-6.80, 2.86, 2.48), 0.11, 0.11, 18, "forge_iron")
    add_pipe_saddle_flange(mb, (-6.80, 0.42, 2.48), "Y", 0.11, mat_key="forge_iron", n_bolts=8)
    add_pipe_saddle_flange(mb, (-6.80, 2.84, 2.48), "Y", 0.11, mat_key="forge_iron", n_bolts=8)
    add_valve_body_and_wheel(mb, (-6.80, 2.18, 2.48), (-6.54, 2.18, 2.48), "Y", "X", 0.11, 0.14, "forge_iron", "copper")

    add_pipe_saddle_flange(mb, (ax, ay, flz + 2.55), "Z", 0.15, mat_key="forge_iron", n_bolts=8)
    pe1_s, pe1_e = add_pipe_elbow_90(mb, (ax, ay, 3.38), (0, 0, 1), (0, -1, 0), 0.155, 0.28, "forge_iron", bend_segs=10, ring_segs=18)
    mb.add_cylinder((ax, ay, flz + 2.55), pe1_s, 0.155, 0.155, 18, "forge_iron")
    pe2_s, pe2_e = add_pipe_elbow_90(mb, (ax, 1.15, 3.38), (0, -1, 0), (1, 0, 0), 0.165, 0.30, "forge_iron", bend_segs=10, ring_segs=18)
    mb.add_cylinder(pe1_e, pe2_s, 0.160, 0.165, 18, "forge_iron")
    mb.add_cylinder(pe2_e, (-5.35, 1.15, 3.38), 0.185, 0.190, 20, "forge_iron")
    add_pipe_saddle_flange(mb, (-5.78, 1.15, 3.38), "X", 0.19, mat_key="forge_iron", n_bolts=8)
    mb.add_bolted_pipe_flange((ax, 2.30, 3.38), "Y", 0.162, 0.23, 0.06, 8)

    z_top_cu = flz + 2.14; x_cu_drop = ax - 0.72
    add_pipe_saddle_flange(mb, (ax - 0.44, ay, z_top_cu), "X", 0.040, mat_key="brass", bolt_mat="steel", n_bolts=6)
    cu_s, cu_e = add_pipe_elbow_90(mb, (x_cu_drop, ay, z_top_cu), (-1, 0, 0), (0, 0, -1), 0.038, 0.095, "copper", collar_mat="brass", bend_segs=10, ring_segs=16)
    mb.add_cylinder((ax - 0.44, ay, z_top_cu), cu_s, 0.038, 0.038, 16, "copper")
    mb.add_cylinder((x_cu_drop, ay, flz + 0.01), cu_e, 0.038, 0.038, 16, "copper")
    add_pipe_saddle_flange(mb, (x_cu_drop, ay, flz + 0.018), "Z", 0.038, mat_key="brass", bolt_mat="steel", n_bolts=6)
    add_pipe_clamp(mb, (x_cu_drop, ay, flz + 1.82), "Z", (ax - 0.56, ay, flz + 1.82), 0.038, "brass")
    add_pipe_clamp(mb, (x_cu_drop, ay, flz + 0.62), "Z", (ax - 0.56, ay, flz + 0.62), 0.038, "brass")
    add_valve_body_and_wheel(mb, (x_cu_drop, ay, flz + 1.32), (x_cu_drop, ay - 0.17, flz + 1.32), "Z", "Y", 0.038, 0.105, "brass", "brass")

    # --- B. TALL 4-TIER HEAVY INDUSTRIAL MAINTENANCE TOOL & SPARE-PARTS SHELVING UNIT (Front -Y Wall: X=-8.42, Y=+0.72) ---
    # Sits strictly against solid front brick wall (+1.70m clear of +X doorway!) stocked w/ spare gears, flanges, oilers, belts & spare 4K Meshy gauge!
    rx_s, ry_s = -8.42, +0.72
    sw, sd, sh = 1.92, 0.56, 2.02
    # 6 heavy timber & iron-shod uprights + diagonal iron rear X-brace
    for sx_p in (rx_s - sw * 0.48, rx_s, rx_s + sw * 0.48):
        for sy_p in (ry_s - sd * 0.46, ry_s + sd * 0.46):
            mb.add_box((sx_p, sy_p, flz + sh * 0.5), (0.075, 0.075, sh), "timber", bevel=0.006)
            mb.add_box((sx_p, sy_p, flz + 0.035), (0.088, 0.088, 0.065), "forge_iron", bevel=0.004)
    mb.add_beam((rx_s - 0.88, ry_s - 0.26, flz + 0.18), (rx_s + 0.88, ry_s - 0.26, flz + 1.88), 0.036, 0.022, "forge_iron", bevel=0.0)
    mb.add_beam((rx_s - 0.88, ry_s - 0.26, flz + 1.88), (rx_s + 0.88, ry_s - 0.26, flz + 0.18), 0.036, 0.022, "forge_iron", bevel=0.0)
    # 4 heavy oak plank shelves + front iron edge rails!
    shelf_zs = [flz + 0.18, flz + 0.74, flz + 1.30, flz + 1.86]
    for sz_s in shelf_zs:
        mb.add_box((rx_s, ry_s, sz_s), (sw, sd, 0.045), "fine_wood", bevel=0.006)
        mb.add_box((rx_s, ry_s + sd * 0.5 + 0.006, sz_s), (sw, 0.014, 0.038), "forge_iron")

    # SHELF 0 (Bottom Z=flz+0.205): Framed Heavy Parts Crates + Bolted Iron Pipe Flanges + Rolled Leather Drive Belt Coils!
    z0 = shelf_zs[0] + 0.024
    add_framed_crate(mb, rx_s - 0.56, ry_s + 0.02, z0, 0.58, 0.44, 0.42, yaw=3.0)
    add_framed_crate(mb, rx_s + 0.06, ry_s + 0.02, z0, 0.46, 0.42, 0.36, yaw=-4.0)
    for fi in range(3):
        mb.add_bolted_pipe_flange((rx_s + 0.58, ry_s + 0.02, z0 + 0.035 + fi * 0.072), "Z", 0.09, 0.17, 0.055, 6)

    # SHELF 1 (Waist Z=flz+0.765): Stacked Copper Gaskets + Brass/Steel Spur Gears + Spun Brass Oilers + Spare Cast-Iron Valve Handwheels!
    z1 = shelf_zs[1] + 0.024
    for gi in range(4):
        mb.add_torus_ring((rx_s - 0.66, ry_s + 0.04, z1 + 0.018 + gi * 0.028), "Z", 0.115, 0.016, 18, 8, "copper")
    add_spur_gear(mb, (rx_s - 0.28, ry_s + 0.04, z1 + 0.028), 0.15, 0.044, 16, "forge_iron", "Z")
    add_spur_gear(mb, (rx_s - 0.24, ry_s + 0.02, z1 + 0.074), 0.11, 0.038, 12, "brass", "Z")
    add_spur_gear(mb, (rx_s - 0.02, ry_s + 0.06, z1 + 0.024), 0.10, 0.036, 12, "steel", "Z")
    # Two Spare Spoked Valve Handwheels stacked neatly + Twin Brass/Copper Pump Oilers!
    for wi, wm in enumerate(["copper", "brass"]):
        wz = z1 + 0.020 + wi * 0.044
        mb.add_torus_ring((rx_s + 0.28, ry_s + 0.04, wz), "Z", 0.115, 0.016, 18, 8, wm)
        mb.add_beam((rx_s + 0.17, ry_s + 0.04, wz), (rx_s + 0.39, ry_s + 0.04, wz), 0.014, 0.014, wm, bevel=0.0)
        mb.add_beam((rx_s + 0.28, ry_s - 0.07, wz), (rx_s + 0.28, ry_s + 0.15, wz), 0.014, 0.014, wm, bevel=0.0)
    for ox_s, mat_s, sc_s in [(rx_s + 0.58, "brass", 1.0), (rx_s + 0.72, "copper", 0.85)]:
        add_lathe_profile(mb, (ox_s, ry_s + 0.06, z1), [(0.052 * sc_s, 0.0), (0.048 * sc_s, 0.065 * sc_s), (0.020 * sc_s, 0.095 * sc_s), (0.005 * sc_s, 0.22 * sc_s)], 14, mat_s)

    # SHELF 2 (Eye-Level Z=flz+1.325): Riveted Steel Tool Chest + Rolled Leather Drive Belts + Spare Brass Lantern + SPARE REUSED 4K MESHY PRESSURE GAUGE!
    z2 = shelf_zs[2] + 0.024
    mb.add_box((rx_s - 0.54, ry_s + 0.02, z2 + 0.13), (0.56, 0.36, 0.26), "forge_iron", bevel=0.010)
    mb.add_box((rx_s - 0.54, ry_s + 0.205, z2 + 0.16), (0.10, 0.02, 0.06), "brass", bevel=0.004)  # clasp
    # Coiled spare stitched leather drive belts!
    for ci in range(2):
        mb.add_torus_ring((rx_s - 0.04 + ci * 0.26, ry_s + 0.04, z2 + 0.062), "Z", 0.105, 0.042, 18, 10, "leather")
    # Spare 4K Meshy Pressure Gauge seated upright in a wooden cradle block on Shelf 2 (facing +Y into room!)
    mb.add_box((rx_s + 0.44, ry_s + 0.06, z2 + 0.032), (0.12, 0.12, 0.064), "timber", bevel=0.006)
    gauge_mounts.append({"name": "SM_SW_MeshyPressureGauge_Shelf", "loc": (rx_s + 0.44, ry_s + 0.06, z2 + 0.215), "rot_z_deg": 180.0 - 14.0, "scale": 0.90})
    # Spare Victorian Caged Brass Oil Lantern sitting on right end of Shelf 2!
    add_hero_brass_lantern(mb, rx_s + 0.72, ry_s + 0.06, z2)

    # SHELF 3 (Top Z=flz+1.885): Spare Wooden Crates & Bundled Spare Copper Pipes!
    z3 = shelf_zs[3] + 0.024
    add_framed_crate(mb, rx_s - 0.56, ry_s, z3, 0.52, 0.42, 0.34, yaw=-6.0)
    add_framed_crate(mb, rx_s + 0.58, ry_s, z3, 0.48, 0.42, 0.32, yaw=8.0)
    for pi in range(3):
        mb.add_cylinder((rx_s - 0.22, ry_s - 0.08 + pi * 0.08, z3 + 0.035), (rx_s + 0.28, ry_s - 0.08 + pi * 0.08, z3 + 0.035), 0.032, 0.032, 12, "copper")

    # --- C. LEFT (-X) WALL LOW UTILITY STORAGE (ALL Z_max <= 1.42m, strictly below -X windows!) ---
    # Reused Direct3D SM_SW_ScrapIronBin_Maint sits cleanly in the center at (-9.14, +2.42, 0.54) (appended in master)!
    # Flanked cleanly by bulging curved-stave hero oil barrels & stacked framed maintenance crates!
    add_hero_barrel(mb, -9.16, +1.48, flz)
    add_framed_crate(mb, -9.12, +3.40, flz, 0.68, 0.64, 0.52, yaw=6.0)
    add_framed_crate(mb, -9.14, +3.42, flz + 0.52, 0.50, 0.48, 0.36, yaw=-14.0)  # Z_top=1.42 < 1.48 window sill!
    # Also tuck a framed spare parts crate neatly right beside the front shelving unit (-6.98, +0.72) (+1.22m clear of doorway!)
    add_framed_crate(mb, -6.98, +0.72, flz, 0.64, 0.54, 0.50, yaw=-4.0)

    # --- D. PIER-MOUNTED HEAVY MAINTENANCE TOOL BOARD (-X Brick Pier between Windows: X=-9.61, Y=+2.40, Z=flz+1.52) ---
    mb.add_box((-9.61, 2.40, flz + 1.52), (0.04, 0.78, 0.82), "timber", bevel=0.008)
    mb.add_box((-9.58, 2.40, flz + 1.78), (0.025, 0.72, 0.045), "forge_iron", bevel=0.004)
    # Hanging heavy pipe wrench, forged crowbar, sledgehammer & 2 copper spare gaskets looped physically OVER iron pegs!
    for py_h, t_len in [(2.12, 0.46), (2.26, 0.52), (2.40, 0.40)]:
        mb.add_cylinder((-9.59, py_h, flz + 1.78), (-9.53, py_h, flz + 1.78), 0.008, 0.008, 8, "iron")
        mb.add_box((-9.55, py_h, flz + 1.77 - t_len * 0.5), (0.016, 0.030, t_len), "steel", bevel=0.003)
        mb.add_torus_ring((-9.55, py_h, flz + 1.77), "X", 0.022, 0.007, 10, 6, "forge_iron")
    for py_g in (2.56, 2.68):
        mb.add_cylinder((-9.59, py_g, flz + 1.78), (-9.53, py_g, flz + 1.78), 0.008, 0.008, 8, "iron")
        mb.add_torus_ring((-9.55, py_g, flz + 1.70), "X", 0.085, 0.012, 18, 8, "copper")  # gasket ring hooked directly over peg!

    # --- E. OPEN CANTILEVERED CAST-IRON A-FRAME SPARE FLANGED PIPE RACK (Back Wall Y=+4.08) ---
    for r_x in (-8.88, -7.82):
        mb.add_box((r_x, 4.10, flz + 0.018), (0.14, 0.56, 0.036), "iron", bevel=0.005)
        mb.add_box((r_x, 4.30, flz + 0.58), (0.065, 0.065, 1.16), "forge_iron", bevel=0.006)
        mb.add_box((r_x, 4.30, flz + 1.15), (0.09, 0.09, 0.05), "iron", bevel=0.005)
        for pz in (flz + 0.28, flz + 0.64, flz + 1.00):
            mb.add_box((r_x, 4.12, pz - 0.098), (0.055, 0.42, 0.048), "forge_iron", bevel=0.005)
            mb.add_beam((r_x, 4.28, pz - 0.22), (r_x, 3.96, pz - 0.10), 0.038, 0.038, "iron", bevel=0.004)
            mb.add_box((r_x, 3.94, pz - 0.045), (0.048, 0.032, 0.085), "iron", bevel=0.004)
    mb.add_beam((-8.88, 4.30, flz + 0.22), (-7.82, 4.30, flz + 0.96), 0.038, 0.038, "iron", bevel=0.0)
    mb.add_beam((-8.88, 4.30, flz + 0.96), (-7.82, 4.30, flz + 0.22), 0.038, 0.038, "iron", bevel=0.0)
    for pz in (flz + 0.28, flz + 0.64, flz + 1.00):
        mb.add_cylinder((-9.16, 4.08, pz), (-7.54, 4.08, pz), 0.072, 0.072, 16, "forge_iron")
        mb.add_bolted_pipe_flange((-9.11, 4.08, pz), "X", 0.072, 0.115, 0.04, 6)
        mb.add_bolted_pipe_flange((-7.59, 4.08, pz), "X", 0.072, 0.115, 0.04, 6)

    # --- F. BOILER HOUSE EXPOSED TIMBER TIE BEAMS + 2 CEILING-ANCHORED PENDANT LAMPS + CONDUIT ---
    bh_tie_z = 4.12
    for tx_b in (-8.50, -6.90):
        mb.add_box((tx_b, 2.40, bh_tie_z), (0.20, 4.20, 0.22), "timber", bevel=0.01)
    mb.add_cylinder((-8.50, 2.40, bh_tie_z - 0.13), (-6.90, 2.40, bh_tie_z - 0.13), 0.014, 0.014, 8, "forge_iron")
    add_hero_pendant_lamp(mb, -8.50, +2.40, 3.20, bh_tie_z - 0.11)
    add_hero_pendant_lamp(mb, -6.90, +2.00, 3.20, bh_tie_z - 0.11)

    return gauge_mounts


# ---------------------------------------------------------------------------
# 6. HERO YARD PROPS: Curved-Stave Barrels, Physically Cradled Firewood Rack, Framed Crates
# ---------------------------------------------------------------------------
def add_hero_barrel(mb: Any, x: float, y: float, z: float, scale: float = 1.0) -> None:
    s = scale
    add_lathe_profile(mb, (x, y, z), [
        (0.245 * s, 0.0), (0.255 * s, 0.04 * s), (0.285 * s, 0.22 * s),
        (0.302 * s, 0.44 * s), (0.285 * s, 0.66 * s), (0.255 * s, 0.84 * s),
        (0.245 * s, 0.88 * s), (0.225 * s, 0.88 * s), (0.225 * s, 0.845 * s),
    ], 18, "timber", cap_bottom=True, cap_top=True)
    for hz, hr in [(0.08, 0.266), (0.27, 0.296), (0.61, 0.296), (0.80, 0.266)]:
        mb.add_cylinder((x, y, z + (hz - 0.024) * s), (x, y, z + (hz + 0.024) * s), hr * s, hr * s, 18, "forge_iron", cap_ends=False)
    mb.add_cylinder((x + 0.10 * s, y - 0.06 * s, z + 0.84 * s), (x + 0.10 * s, y - 0.06 * s, z + 0.87 * s), 0.024 * s, 0.020 * s, 10, "fine_wood")


def add_framed_crate(mb: Any, x: float, y: float, z: float, sx: float, sy: float, sz: float, yaw: float = 0.0) -> None:
    mb.add_box((x, y, z + sz * 0.5), (sx - 0.05, sy - 0.05, sz - 0.04), "timber_light", rot_deg=(0, 0, yaw))
    ca, sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    def cpos(lx, ly, lz):
        return (x + lx * ca - ly * sa, y + lx * sa + ly * ca, z + lz)
    hx, hy = sx * 0.5 - 0.03, sy * 0.5 - 0.03
    for ix in (-1, +1):
        for iy in (-1, +1):
            mb.add_box(cpos(ix * hx, iy * hy, sz * 0.5), (0.065, 0.065, sz), "timber", rot_deg=(0, 0, yaw), bevel=0.005)
            mb.add_box(cpos(ix * (hx + 0.006), iy * (hy + 0.006), sz - 0.045), (0.075, 0.075, 0.06), "forge_iron", rot_deg=(0, 0, yaw))
            mb.add_box(cpos(ix * (hx + 0.006), iy * (hy + 0.006), 0.045), (0.075, 0.075, 0.06), "forge_iron", rot_deg=(0, 0, yaw))
    for rz in (0.04, sz - 0.04):
        mb.add_box(cpos(0, -hy, rz), (sx, 0.065, 0.075), "timber", rot_deg=(0, 0, yaw), bevel=0.005)
        mb.add_box(cpos(0, +hy, rz), (sx, 0.065, 0.075), "timber", rot_deg=(0, 0, yaw), bevel=0.005)
        mb.add_box(cpos(-hx, 0, rz), (0.065, sy, 0.075), "timber", rot_deg=(0, 0, yaw), bevel=0.005)
        mb.add_box(cpos(+hx, 0, rz), (0.065, sy, 0.075), "timber", rot_deg=(0, 0, yaw), bevel=0.005)


def add_hero_firewood_rack(mb: Any, x: float, y: float, z: float, yaw_deg: float = 0.0) -> None:
    ca, sa = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    def fpos(lx, ly, lz):
        return (x + lx * ca - ly * sa, y + lx * sa + ly * ca, z + lz)
    rack_len = 1.66
    for sx_sk in (-0.30, +0.30):
        mb.add_box(fpos(sx_sk, 0.0, 0.055), (0.10, rack_len + 0.14, 0.11), "timber", rot_deg=(0, 0, yaw_deg), bevel=0.008)
    for sy_ep in (-rack_len * 0.5 - 0.04, +rack_len * 0.5 + 0.04):
        for sx_ep in (-0.32, +0.32):
            mb.add_box(fpos(sx_ep, sy_ep, 0.52), (0.09, 0.09, 1.04), "timber", rot_deg=(0, 0, yaw_deg), bevel=0.008)
        mb.add_box(fpos(0.0, sy_ep, 0.16), (0.76, 0.06, 0.08), "timber", rot_deg=(0, 0, yaw_deg))
        mb.add_box(fpos(0.0, sy_ep, 0.92), (0.76, 0.06, 0.08), "timber", rot_deg=(0, 0, yaw_deg))
        mb.add_box(fpos(0.0, sy_ep, 0.08), (0.78, 0.11, 0.05), "forge_iron", rot_deg=(0, 0, yaw_deg))

    rng = random.Random(5109)
    r_nom = 0.105; pitch = 2.0 * r_nom * 1.02; dz_row = pitch * 0.855
    mi_bark = mb._mat_idx("log_bark"); mi_end = mb._mat_idx("log_endgrain")
    for row, count in enumerate([7, 6, 5, 4]):
        y_start = -0.5 * (count - 1) * pitch
        z_row = 0.11 + r_nom + row * dz_row
        for i in range(count):
            ly = y_start + i * pitch + rng.uniform(-0.008, 0.008)
            r0 = r_nom * rng.uniform(0.90, 1.04); r1 = r_nom * rng.uniform(0.88, 1.02)
            log_hl = 0.45 + rng.uniform(-0.03, 0.03); lx_jit = rng.uniform(-0.025, 0.025)
            p0 = Vector(fpos(-log_hl + lx_jit, ly, z_row)); p1 = Vector(fpos(+log_hl + lx_jit, ly, z_row))
            d = p1 - p0; mid = 0.5 * (p0 + p1)
            q = d.normalized().to_track_quat("Z", "X")
            res = bmesh.ops.create_cone(mb.bm, cap_ends=True, cap_tris=True, segments=12, radius1=r0, radius2=r1, depth=d.length, matrix=Matrix.Translation(mid) @ q.to_matrix().to_4x4())
            faces = list({f for v in res["verts"] for f in v.link_faces}); inv_q = q.inverted()
            for f in faces:
                lnrm = inv_q @ f.normal
                if abs(lnrm.z) > 0.72:
                    f.material_index = mi_end; f.smooth = False
                    for lp in f.loops:
                        lc = inv_q @ (lp.vert.co - mid)
                        lp[mb.uv_layer].uv = (0.5 + lc.x / (2.22 * max(r0, r1)), 0.5 + lc.y / (2.22 * max(r0, r1)))
                else:
                    f.material_index = mi_bark; f.smooth = True
                    for lp in f.loops:
                        lc = inv_q @ (lp.vert.co - mid)
                        lp[mb.uv_layer].uv = (math.atan2(lc.y, lc.x) * r0 * 1.4, (lc.z + log_hl) * 1.1)


# ---------------------------------------------------------------------------
# 10. R2 ARCHITECTURAL POLISH HELPERS (Shared by Repaired V5 & Ruined V1!)
#     A. Monumental Victorian Gable Truss + Vertical Board-and-Batten + Louver Vent + Hoist I-Beam
#     B. Individual Beveled-Plank Loading Porch Ramp + Bolted Curbs & Traction Cleats
#     C. Hand-Built Slatted-Hardwood Cargo Cart w/ Forged-Iron Corner Straps & Spoked Wheels
# ---------------------------------------------------------------------------
def build_detailed_workshop_gable(
    mb: Any, x0: float, x1: float, y_face: float, out_sign: float,
    eave_z: float, peak_h: float, ruined: bool = False, has_hoist: bool = True,
) -> None:
    """Victorian industrial exposed Queen-Post + King-Post timber gable assembly with recessed
    vertical board-and-batten oak infill, bolted forged-iron gusset plates, double-tier bargeboards,
    7 chamfered purlin tails, 4 eave knee braces, recessed louvered attic vent & front hoist beam."""
    xc = 0.5 * (x0 + x1)
    w = x1 - x0
    half_w = w * 0.5
    slope = peak_h / half_w  # dz per dx from ridge

    m_beam = "timber_rotten" if ruined else "timber"
    m_infill = "timber_light"  # crisp lighter sun-weathered oak (even in Ruined -> bold contrast!)
    m_iron = "forge_iron"      # uses weathered forged-iron 2K PBR (w/ dark oxidized rust patina in UE5 Ruined — never flat orange!)
    m_bolt = "rust_heavy" if ruined else "steel"

    def roof_z_at(x: float) -> float:
        return eave_z + peak_h - abs(x - xc) * slope

    # 1. Recessed vertical-grain gable backing + 3D vertical board-and-batten strips (recessed behind structural truss!)
    y_back = y_face - out_sign * 0.16
    mb.add_gable_prism(xc, y_back, eave_z, w - 0.04, 0.16, peak_h - 0.04, "Y", m_infill, uv_rot90=True)

    # Vertical board-and-batten cover strips across gable face (gives real vertical shadow ribs!)
    y_bat = y_back + out_sign * 0.095
    n_bats = 23
    for bi in range(n_bats):
        bx = x0 + 0.30 + bi * ((w - 0.60) / (n_bats - 1))
        # Skip battens inside the central recessed attic vent bay (xc +- 0.78, Z in [eave_z+0.34, eave_z+1.44])
        z_top_b = roof_z_at(bx) - 0.14
        if z_top_b <= eave_z + 0.18:
            continue
        if ruined and bi in (6, 17):
            continue  # 2 weathered missing battens in Ruined state!
        if abs(bx - xc) < 0.78:
            # Only place short upper battens above the collar beam (Z > eave_z + 1.54)
            z0_b = eave_z + 1.54
            if z_top_b > z0_b + 0.10:
                mb.add_box((bx, y_bat, 0.5 * (z0_b + z_top_b)), (0.052, 0.036, z_top_b - z0_b),
                           m_infill, bevel=0.004, uv_rot90=True, plank_uv_idx=bi)
            continue
        bh = z_top_b - (eave_z + 0.12)
        rot_b = (0.0, 5.5 if (ruined and bi == 15) else 0.0, 0.0)
        mb.add_box((bx, y_bat, eave_z + 0.12 + bh * 0.5), (0.052, 0.036, bh),
                   m_infill, rot_deg=rot_b, bevel=0.004, uv_rot90=True, plank_uv_idx=bi)

    # 2. Monumental Protruding Structural Truss Plane (proud +24 cm in front of gable infill!)
    y_truss = y_face + out_sign * 0.08
    # Heavy chamfered horizontal Tie-Beam + forged-iron drip weather flashing separating brick & gable
    tie_x0 = x0 - 0.30
    tie_x1 = x1 + 0.18  # tucked neatly at +X porch roof junction
    mb.add_box((0.5 * (tie_x0 + tie_x1), y_truss, eave_z + 0.02), (tie_x1 - tie_x0, 0.28, 0.28),
               m_beam, bevel=0.014, plank_uv_idx=0)
    mb.add_box((0.5 * (tie_x0 + tie_x1), y_truss + out_sign * 0.04, eave_z - 0.12),
               (tie_x1 - tie_x0 + 0.06, 0.32, 0.045), m_iron, bevel=0.006)
    mb.add_box((0.5 * (tie_x0 + tie_x1), y_truss + out_sign * 0.02, eave_z + 0.175),
               (tie_x1 - tie_x0 + 0.04, 0.30, 0.035), m_beam, bevel=0.006, plank_uv_idx=1)

    # Heavy Principal Rafters in the structural truss plane
    mb.add_beam((x0 - 0.42, y_truss, roof_z_at(x0 - 0.42) - 0.04), (xc, y_truss, eave_z + peak_h - 0.02),
                0.24, 0.26, m_beam, bevel=0.012)
    mb.add_beam((x1 + 0.42, y_truss, roof_z_at(x1 + 0.42) - 0.04), (xc, y_truss, eave_z + peak_h - 0.02),
                0.24, 0.26, m_beam, bevel=0.012)

    # Mid-height heavy horizontal Collar Beam (Z = eave_z + 1.48) spanning cleanly between principal rafters
    col_z = eave_z + 1.48
    col_hw = (peak_h - 1.48) / slope - 0.06
    mb.add_box((xc, y_truss, col_z), (col_hw * 2.0, 0.22, 0.22), m_beam, bevel=0.012, plank_uv_idx=2)

    # Twin Heavy Inner Queen Posts framing the central attic louver vent bay (xc +- 0.88)
    qp_dx = 0.88
    for sgn in (-1, +1):
        qx = xc + sgn * qp_dx
        qz_top = roof_z_at(qx) - 0.06
        qh = qz_top - (eave_z + 0.10)
        mb.add_box((qx, y_truss, eave_z + 0.10 + qh * 0.5), (0.22, 0.24, qh),
                   m_beam, bevel=0.010, uv_rot90=True, plank_uv_idx=3)
        # Flared timber corbel shoulder bracing Queen Post into Tie-Beam
        mb.add_beam((qx, y_truss, eave_z + 0.44), (qx + sgn * 0.42, y_truss, eave_z + 0.12), 0.16, 0.18, m_beam, bevel=0.008)
        # Bold Primary Diagonal Compression Strut springing from Queen-Post base outward to mid-rafter!
        sx_mid = xc + sgn * 2.55
        mb.add_beam((qx + sgn * 0.06, y_truss, eave_z + 0.18), (sx_mid, y_truss, roof_z_at(sx_mid) - 0.10),
                    0.18, 0.20, m_beam, bevel=0.009)
        # Outer Secondary Queen Stud at xc +- 2.55 + Outer Diagonal Knee Strut toward eave corner!
        oz_top = roof_z_at(sx_mid) - 0.08
        oh = oz_top - (eave_z + 0.10)
        mb.add_box((sx_mid, y_truss, eave_z + 0.10 + oh * 0.5), (0.18, 0.22, oh),
                   m_beam, bevel=0.009, uv_rot90=True, plank_uv_idx=4)
        sx_out = xc + sgn * 3.78
        mb.add_beam((sx_mid + sgn * 0.04, y_truss, eave_z + 0.18), (sx_out, y_truss, roof_z_at(sx_out) - 0.10),
                    0.15, 0.17, m_beam, bevel=0.008)

    # Heavy Upper King Post rising from Collar Beam (col_z) to Ridge Apex + Twin Upper V-Struts
    uk_h = (eave_z + peak_h - 0.04) - (col_z + 0.04)
    mb.add_box((xc, y_truss, col_z + 0.04 + uk_h * 0.5), (0.24, 0.25, uk_h),
               m_beam, bevel=0.011, uv_rot90=True, plank_uv_idx=5)
    for sgn in (-1, +1):
        mb.add_beam((xc, y_truss, col_z + 0.10), (xc + sgn * 0.92, y_truss, roof_z_at(xc + sgn * 0.92) - 0.08),
                    0.14, 0.16, m_beam, bevel=0.007)

    # 3. Bolted Forged-Iron Structural Gusset Plates, U-Stirrups & Hex Bolts at Every Major Node!
    def add_bolted_plate(cx_p: float, cz_p: float, pw_p: float, ph_p: float, bolt_dx: float, bolt_dz: float) -> None:
        mb.add_box((cx_p, y_truss + out_sign * 0.125, cz_p), (pw_p, 0.032, ph_p), m_iron, bevel=0.005)
        for bx_o in (-bolt_dx, +bolt_dx):
            for bz_o in (-bolt_dz, +bolt_dz):
                mb.add_cylinder(
                    (cx_p + bx_o, y_truss + out_sign * 0.12, cz_p + bz_o),
                    (cx_p + bx_o, y_truss + out_sign * 0.165, cz_p + bz_o),
                    0.020, 0.020, 6, m_bolt,
                )

    # Ridge Apex Gusset Plate + Collar-Beam T-Strap Plate
    add_bolted_plate(xc, eave_z + peak_h - 0.26, 0.56, 0.34, 0.18, 0.10)
    add_bolted_plate(xc, col_z + 0.04, 0.52, 0.34, 0.17, 0.10)
    for sgn in (-1, +1):
        # Queen-Post base iron tie straps at Tie-Beam
        add_bolted_plate(xc + sgn * qp_dx, eave_z + 0.08, 0.42, 0.36, 0.13, 0.11)
        # Collar-Beam / Queen-Post iron node plates
        add_bolted_plate(xc + sgn * qp_dx, col_z, 0.38, 0.30, 0.12, 0.09)
        # Outer Queen-Stud / Tie-Beam iron straps
        add_bolted_plate(xc + sgn * 2.55, eave_z + 0.06, 0.34, 0.30, 0.10, 0.09)

    # 4. Recessed Framed Industrial Louvered Attic Vent Window (Centered cleanly between Twin Queen Posts!)
    vw_o, vh_o = 1.48, 1.06
    vz_c = eave_z + 0.80  # sits strictly inside [eave_z+0.27 .. eave_z+1.33], well below Collar Beam (1.48)!
    y_vent = y_face - out_sign * 0.02
    # Deep dark recessed shadow-box backing behind louvers (strictly non-emissive matte blackened iron!)
    mb.add_box((xc, y_back + out_sign * 0.06, vz_c), (vw_o - 0.14, 0.04, vh_o - 0.14), "iron")
    # Heavy perimeter timber vent casing + proud weathered drip sill & lintel
    mb.add_box((xc, y_vent + out_sign * 0.05, vz_c - vh_o * 0.5 - 0.04), (vw_o + 0.16, 0.24, 0.10), m_beam, bevel=0.010, plank_uv_idx=1)
    mb.add_box((xc, y_vent + out_sign * 0.04, vz_c + vh_o * 0.5 + 0.04), (vw_o + 0.14, 0.22, 0.10), m_beam, bevel=0.010, plank_uv_idx=2)
    for sgn in (-1, +1):
        mb.add_box((xc + sgn * (vw_o * 0.5 - 0.04), y_vent + out_sign * 0.02, vz_c), (0.10, 0.18, vh_o),
                   m_beam, bevel=0.008, uv_rot90=True, plank_uv_idx=3)
    # Central vertical forged-iron mullion bar splitting the vent into twin industrial louver bays
    mb.add_box((xc, y_vent + out_sign * 0.03, vz_c), (0.055, 0.14, vh_o - 0.06), m_iron, bevel=0.005)
    # 7 angled ventilation louver slats (in Ruined: 1 missing + 1 crooked sagging slat!)
    n_slats = 7
    for si in range(n_slats):
        if ruined and si == 2:
            continue
        sz_s = (vz_c - vh_o * 0.5 + 0.12) + si * ((vh_o - 0.24) / (n_slats - 1))
        rot_s = (out_sign * 34.0, 8.5 if (ruined and si == 4) else 0.0, 0.0)
        mb.add_box((xc, y_vent + out_sign * 0.01, sz_s), (vw_o - 0.20, 0.12, 0.032),
                   m_infill, rot_deg=rot_s, bevel=0.003, plank_uv_idx=si)

    # 5. Deep Overhanging Double-Tier Bargeboards, 7 Chamfered Purlin Tails & 4 Heavy Eave Knee Braces!
    ov_y = 0.52
    y_barge = y_face + out_sign * (ov_y - 0.05)
    # Outer overhanging heavy bargeboards + stepped upper fascia trim
    for sgn, x_end in [(-1, x0 - 0.48), (+1, x1 + 0.48)]:
        p_lo = (x_end, y_barge, roof_z_at(x_end) - 0.06)
        p_hi = (xc, y_barge, eave_z + peak_h - 0.01)
        mb.add_beam(p_lo, p_hi, 0.11, 0.28, m_beam, bevel=0.009)
        mb.add_beam((x_end, y_barge + out_sign * 0.045, roof_z_at(x_end) + 0.05),
                    (xc, y_barge + out_sign * 0.045, eave_z + peak_h + 0.10), 0.055, 0.10, m_iron, bevel=0.004)
    # Turned/chamfered bargeboard apex drop finial pendant under the overhang peak
    mb.add_box((xc, y_barge, eave_z + peak_h - 0.28), (0.16, 0.14, 0.54), m_beam, bevel=0.012, uv_rot90=True)
    mb.add_box((xc, y_barge + out_sign * 0.03, eave_z + peak_h - 0.04), (0.34, 0.16, 0.18), m_iron, bevel=0.006)

    # 7 Protruding Chamfered Purlin Tails spanning cleanly from wall through the full 52cm roof overhang!
    purlin_xs = [xc, xc - 1.50, xc + 1.50, xc - 2.95, xc + 2.95, x0 + 0.22, x1 - 0.22]
    y_p0 = y_face - out_sign * 0.18
    y_p1 = y_face + out_sign * (ov_y + 0.04)
    for pi, px in enumerate(purlin_xs):
        pz = roof_z_at(px) - 0.16
        mb.add_box((px, 0.5 * (y_p0 + y_p1), pz), (0.18, abs(y_p1 - y_p0), 0.22),
                   m_beam, bevel=0.010, plank_uv_idx=pi)
        # Forged-iron purlin end strap cap catching side highlights
        mb.add_box((px, y_p1 - out_sign * 0.06, pz), (0.20, 0.07, 0.24), m_iron, bevel=0.005)

    # 4 Architectural Eave & Mid-Slope Overhang Corbel Knee Braces (clear of doors, windows & porch roof!)
    for kx, kz_bot, kz_top in [
        (x0 + 0.22, eave_z - 0.72, roof_z_at(x0 + 0.22) - 0.18),
        (x1 - 0.24, eave_z - 0.72, roof_z_at(x1 - 0.24) - 0.18),
        (xc - 2.55, eave_z + 0.58, roof_z_at(xc - 2.55) - 0.18),
        (xc + 2.55, eave_z + 0.58, roof_z_at(xc + 2.55) - 0.18),
    ]:
        mb.add_beam((kx, y_face + out_sign * 0.02, kz_bot), (kx, y_barge - out_sign * 0.04, kz_top),
                    0.14, 0.16, m_beam, bevel=0.008)
        # Small forged-iron foot bracket anchoring brace cleanly to truss/wall
        mb.add_box((kx, y_face + out_sign * 0.05, kz_bot), (0.18, 0.08, 0.18), m_iron, bevel=0.005)

    # 6. Cantilevered Victorian Forged-Iron Gable Hoist Monorail I-Beam & Spoked Pulley (Front Gable Only!)
    if has_hoist:
        hz = eave_z + peak_h - 0.44
        hy0 = y_face - out_sign * 0.10
        hy1 = y_face + out_sign * 1.18  # projects 66cm cleanly past the 52cm roof overhang!
        hlen = abs(hy1 - hy0)
        hym = 0.5 * (hy0 + hy1)
        # Authentic I-beam profile: vertical web + top & bottom flanges + end bumper plate
        mb.add_box((xc, hym, hz), (0.045, hlen, 0.18), m_iron, bevel=0.004)
        mb.add_box((xc, hym, hz + 0.095), (0.14, hlen, 0.030), m_iron, bevel=0.004)
        mb.add_box((xc, hym, hz - 0.095), (0.14, hlen, 0.030), m_iron, bevel=0.004)
        mb.add_box((xc, hy1, hz), (0.16, 0.032, 0.24), m_iron, bevel=0.004)
        # Diagonal forged-iron under-brace rod anchored solidly back into Collar Beam at Z=col_z
        mb.add_beam((xc, y_truss + out_sign * 0.10, col_z + 0.06), (xc, y_face + out_sign * 0.82, hz - 0.08),
                    0.042, 0.042, m_iron, bevel=0.004)
        # Hoist pulley trolley & spoked cast-iron wheel suspended under cantilevered I-beam tip
        py_pul = y_face + out_sign * 0.96
        mb.add_box((xc, py_pul, hz - 0.14), (0.16, 0.18, 0.10), m_iron, bevel=0.005)
        mb.add_torus_ring((xc, py_pul, hz - 0.30), "X", 0.135, 0.024, 18, 8, m_iron)
        mb.add_cylinder((xc - 0.045, py_pul, hz - 0.30), (xc + 0.045, py_pul, hz - 0.30), 0.042, 0.042, 12, m_bolt)
        for sp in range(4):
            a = math.radians(sp * 45.0)
            mb.add_beam((xc, py_pul - math.cos(a) * 0.13, hz - 0.30 - math.sin(a) * 0.13),
                        (xc, py_pul + math.cos(a) * 0.13, hz - 0.30 + math.sin(a) * 0.13), 0.018, 0.018, m_iron, bevel=0.0)
        # Vertical chain stub + forged hook (short intact hoist drop in V5; shorter snapped stub in Ruined!)
        n_links = 5 if ruined else 9
        for li in range(n_links):
            lz_c = hz - 0.44 - li * 0.075
            ax_l = "X" if (li % 2 == 0) else "Y"
            mb.add_torus_ring((xc, py_pul, lz_c), ax_l, 0.036, 0.010, 10, 6, m_iron)
        if not ruined:
            hz_hk = hz - 0.44 - n_links * 0.075
            mb.add_cylinder((xc, py_pul, hz_hk - 0.06), (xc, py_pul, hz_hk + 0.03), 0.026, 0.026, 10, m_bolt)
            mb.add_torus_ring((xc, py_pul, hz_hk - 0.11), "X", 0.055, 0.016, 12, 6, m_iron)


def build_detailed_loading_porch_ramp(
    mb: Any, x0: float, x1: float, y_low: float, y_high: float,
    z_low: float, z_high: float, ruined: bool = False,
) -> None:
    """High-detail individual beveled transverse oak plank loading ramp over a dark structural
    under-carriage, bolted side wheel-curbs, iron toe-plate flashing & anti-slip cleats."""
    m_beam = "timber_rotten" if ruined else "timber"
    m_plank = "timber_light"  # crisp lighter sun-weathered oak deck planks!
    m_iron = "forge_iron"     # authentic dark weathered forged-iron straps w/ UE5 Ruined patina!
    m_bolt = "rust_heavy" if ruined else "steel"

    xc = 0.5 * (x0 + x1)
    rw = x1 - x0
    run_y = y_high - y_low
    rise_z = z_high - z_low
    ramp_ang = math.degrees(math.atan2(rise_z, run_y))
    ramp_len = math.hypot(rise_z, run_y)
    # Surface normal vector pointing up-and-back perpendicular to ramp slope
    n_y = -rise_z / ramp_len
    n_z = run_y / ramp_len

    # 1. Recessed solid dark structural sub-wedge seated 5.2 cm BELOW top plank surface (ZERO gap see-through!)
    mb.add_wedge_ramp(x0 + 0.04, x1 - 0.04, y_low + 0.06, y_high, z_low, max(z_low + 0.04, z_high - 0.055), m_beam)
    # Exposed dark timber side-skirt stringer beams + vertical riser posts along outer ramp sides
    for sx_sk in (x0 + 0.04, x1 - 0.04):
        mb.add_beam((sx_sk, y_low + 0.05, z_low + 0.06), (sx_sk, y_high, z_high - 0.08), 0.10, 0.16, m_beam, bevel=0.008)
        for fy in (0.35, 0.70):
            py_s = y_low + fy * run_y
            pz_s = z_low + fy * rise_z - 0.08
            if pz_s > 0.10:
                mb.add_box((sx_sk, py_s, pz_s * 0.5), (0.12, 0.12, pz_s), m_beam, bevel=0.006)

    # 2. 16 Individual Beveled Transverse Oak Ramp Planks (crisp 1.5 cm shadow gaps + per-plank aligned UVs!)
    n_planks = 16
    p_pitch = ramp_len / n_planks
    p_len = p_pitch - 0.015  # crisp 1.5 cm shadow gap between every plank!
    p_thk = 0.052
    for i in range(n_planks):
        t = (i + 0.5) / n_planks
        py = y_low + t * run_y - n_y * (p_thk * 0.5)
        pz = z_low + t * rise_z - n_z * (p_thk * 0.5)
        # Subtle weathering variation: 2 patched fine_wood planks in Repaired, 1 gently skewed plank in Ruined!
        if (not ruined) and i in (4, 11):
            p_mat = "fine_wood"
            p_rot90 = True
        else:
            p_mat = m_plank
            p_rot90 = False
        roll_j = 2.0 if (ruined and i == 5) else 0.0
        mb.add_box(
            (xc, py, pz), (rw - 0.14, p_len, p_thk), p_mat,
            rot_deg=(ramp_ang, roll_j, 0.0), bevel=0.006, uv_rot90=p_rot90, plank_uv_idx=i,
        )
        # Forged-iron mend strap bolted across cracked plank #10 in Ruined state!
        if ruined and i == 10:
            mb.add_box((xc + 0.24, y_low + t * run_y + n_y * 0.010, z_low + t * rise_z + n_z * 0.010),
                       (0.54, 0.065, 0.016), m_iron, rot_deg=(ramp_ang, 0.0, 0.0), bevel=0.003)
            for bx_m in (-0.20, +0.20):
                mb.add_cylinder(
                    (xc + 0.24 + bx_m, y_low + t * run_y, z_low + t * rise_z - 0.01),
                    (xc + 0.24 + bx_m, y_low + t * run_y + n_y * 0.025, z_low + t * rise_z + n_z * 0.025),
                    0.014, 0.014, 6, m_bolt,
                )

    # 3. Anti-Slip Oak Traction Cleats w/ Forged-Iron End Bolts (7 intact in V5; 5 weathered/1 crooked in Ruined!)
    for k in range(7):
        if ruined and k in (2, 5):
            continue
        t = (k + 0.85) / 7.5
        cy_c = y_low + t * run_y + n_y * 0.012
        cz_c = z_low + t * rise_z + n_z * 0.012
        yaw_c = 5.0 if (ruined and k == 3) else 0.0
        mb.add_box((xc, cy_c, cz_c), (rw - 0.30, 0.050, 0.024), m_beam,
                   rot_deg=(ramp_ang, 0.0, yaw_c), bevel=0.004, plank_uv_idx=k + 2)

    # 4. Heavy Chamfered Side Wheel-Curbs + Bolted Forged-Iron Clamp Straps + Iron Toe Flashing Plate!
    for cx_curb in (x0 + 0.055, x1 - 0.055):
        mb.add_box((cx_curb, 0.5 * (y_low + y_high), 0.5 * (z_low + z_high) + 0.055),
                   (0.11, ramp_len - 0.04, 0.11), m_beam, rot_deg=(ramp_ang, 0.0, 0.0), bevel=0.009, plank_uv_idx=0)
        for st in (0.14, 0.48, 0.84):
            sy_b = y_low + st * run_y
            sz_b = z_low + st * rise_z + 0.055
            mb.add_box((cx_curb, sy_b, sz_b), (0.132, 0.070, 0.125), m_iron, rot_deg=(ramp_ang, 0.0, 0.0), bevel=0.004)
            mb.add_cylinder((cx_curb, sy_b, sz_b + 0.055), (cx_curb, sy_b, sz_b + 0.080), 0.014, 0.014, 6, m_bolt)
    # Forged-iron toe transition ramp plate at ground contact (y = y_low, Z = 0.0)
    mb.add_box((xc, y_low + 0.04, z_low + 0.016), (rw + 0.02, 0.14, 0.022), m_iron, rot_deg=(ramp_ang, 0.0, 0.0), bevel=0.004)


def build_detailed_cargo_cart(
    mb: Any, wx: float, wy: float, wyaw: float, ruined: bool = False,
) -> None:
    """Victorian hand-built 4-wheel slatted hardwood cargo cart with 3-tier framed plank sides,
    vertical side stanchions, forged-iron corner angle straps & rivets, spoked wooden wheels
    with iron tires, and crisp contrasting wood & iron silhouettes (zero muddy blobbing!)."""
    m_plank = "fine_wood"  # crisp 2K warm walnut-oak (distinct from porch oak & dark beams!)
    m_frame = "timber_rotten" if ruined else "timber"
    m_wheel_wood = "timber_light"
    m_iron = "forge_iron"  # dark weathered forged iron (UE5 Ruined applies mottled 0.72 rust patina cleanly!)
    m_bolt = "rust_heavy" if ruined else "steel"

    if ruined:
        # Front-right (+X, -Y) wheel popped off -> cart tilts gently down toward (+X, -Y) around the intact diagonal!
        # Wheels (-0.82,-0.68) & (+0.82,+0.68) kiss dirt at Z ~ +0.01..+0.02m (zero float, zero deep sink)!
        cart_rot = (+5.2, +6.4, wyaw)
        z_lift = -0.015
    else:
        cart_rot = (0.0, 0.0, wyaw)
        z_lift = 0.0

    m_cart = (
        Matrix.Translation(Vector((wx, wy, z_lift)))
        @ Euler((math.radians(cart_rot[0]), math.radians(cart_rot[1]), math.radians(cart_rot[2])), "XYZ").to_matrix().to_4x4()
    )

    def wpos(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
        return tuple(m_cart @ Vector((lx, ly, lz)))

    # 1. Heavy Under-Chassis: Twin Axles, Bolsters & Longitudinal Reach Beams
    for lx in (-0.82, +0.82):
        mb.add_beam(wpos(lx, -0.76, 0.44), wpos(lx, +0.76, 0.44), 0.11, 0.11, m_frame, bevel=0.006)
        mb.add_box(wpos(lx, 0.0, 0.52), (0.14, 1.24, 0.09), m_frame, rot_deg=cart_rot, bevel=0.006)
        # Forged-iron axle U-clamps
        for ly_c in (-0.48, +0.48):
            mb.add_box(wpos(lx, ly_c, 0.48), (0.16, 0.06, 0.16), m_iron, rot_deg=cart_rot, bevel=0.004)
    for ly_r in (-0.42, +0.42):
        mb.add_box(wpos(0.0, ly_r, 0.56), (2.28, 0.09, 0.08), m_frame, rot_deg=cart_rot, bevel=0.005)

    # 2. Spoked Wooden Cart Wheels w/ Contrasting Iron Tires, Wooden Felloes & Iron Hub Bands
    for lx in (-0.82, +0.82):
        for ly in (-0.68, +0.68):
            if ruined and lx > 0 and ly < 0:
                # Exposed rusted axle stub where front-right wheel popped off + ground chock block beneath!
                mb.add_beam(wpos(lx, ly - 0.10, 0.44), wpos(lx, ly + 0.08, 0.44), 0.08, 0.08, m_iron, bevel=0.0)
                continue
            c_wh = wpos(lx, ly, 0.44)
            # 16-segment wooden felloe rim + outer forged-iron steel tire hoop
            n_seg = 16
            for sp in range(n_seg):
                a0 = math.radians(sp * (360.0 / n_seg))
                a1 = math.radians((sp + 1) * (360.0 / n_seg))
                p0_in = wpos(lx + math.cos(a0) * 0.37, ly, 0.44 + math.sin(a0) * 0.37)
                p1_in = wpos(lx + math.cos(a1) * 0.37, ly, 0.44 + math.sin(a1) * 0.37)
                p0_out = wpos(lx + math.cos(a0) * 0.42, ly, 0.44 + math.sin(a0) * 0.42)
                p1_out = wpos(lx + math.cos(a1) * 0.42, ly, 0.44 + math.sin(a1) * 0.42)
                mb.add_beam(p0_in, p1_in, 0.068, 0.056, m_wheel_wood, bevel=0.0)
                mb.add_beam(p0_out, p1_out, 0.076, 0.024, m_iron, bevel=0.0)
            # 8 crisp turned wooden spokes
            for sp in range(8):
                a = math.radians(sp * 45.0)
                p_rim = wpos(lx + math.cos(a) * 0.36, ly, 0.44 + math.sin(a) * 0.36)
                mb.add_beam(c_wh, p_rim, 0.040, 0.040, m_plank, bevel=0.0)
            # Turned hub + twin iron hub bands + projecting steel axle cap
            mb.add_cylinder(wpos(lx, ly - 0.095, 0.44), wpos(lx, ly + 0.095, 0.44), 0.092, 0.092, 14, m_frame)
            mb.add_cylinder(wpos(lx, ly - 0.075, 0.44), wpos(lx, ly - 0.045, 0.44), 0.102, 0.102, 14, m_iron)
            mb.add_cylinder(wpos(lx, ly + 0.045, 0.44), wpos(lx, ly + 0.075, 0.44), 0.102, 0.102, 14, m_iron)
            mb.add_cylinder(wpos(lx, ly - 0.115, 0.44), wpos(lx, ly + 0.115, 0.44), 0.042, 0.042, 8, m_bolt)

    # 3. Slatted Hardwood Cart Bed (7 Individual Beveled Longitudinal Planks w/ 1.2 cm Gaps!)
    bed_w = 1.24
    n_bed = 7
    bp_w = bed_w / n_bed
    for bi in range(n_bed):
        ly_p = -bed_w * 0.5 + (bi + 0.5) * bp_w
        mb.add_box(wpos(0.0, ly_p, 0.625), (2.28, bp_w - 0.012, 0.055), m_plank,
                   rot_deg=cart_rot, bevel=0.005, uv_rot90=True, plank_uv_idx=bi)

    # 4. 3-Tier Framed Plank Side & End Walls + Heavy Vertical Stanchion Ribs + Forged-Iron Corner Angle Straps!
    # Long Left (-Y) & Right (+Y) sides: 3 individual horizontal planks each
    tier_zs = (0.76, 0.96, 1.16)
    for side_y in (-0.60, +0.60):
        for ti, tz in enumerate(tier_zs):
            # In Ruined, break top right side plank slightly shorter for clear wear storytelling
            plen = 1.72 if (ruined and side_y < 0 and ti == 2) else 2.26
            px_c = -0.24 if (ruined and side_y < 0 and ti == 2) else 0.0
            mb.add_box(wpos(px_c, side_y, tz), (plen, 0.052, 0.184), m_plank,
                       rot_deg=cart_rot, bevel=0.005, uv_rot90=True, plank_uv_idx=ti)
        # Beveled dark top gunwale cap rail
        mb.add_box(wpos(0.0, side_y, 1.28), (2.32, 0.088, 0.062), m_frame, rot_deg=cart_rot, bevel=0.006)
        # 4 heavy exterior vertical stanchion ribs + iron strap bolts per long side!
        out_y = side_y + (0.048 if side_y > 0 else -0.048)
        for rx_s in (-1.08, -0.36, +0.36, +1.08):
            mb.add_box(wpos(rx_s, out_y, 0.96), (0.078, 0.048, 0.70), m_frame, rot_deg=cart_rot, bevel=0.005)
            mb.add_box(wpos(rx_s, out_y + (0.020 if side_y > 0 else -0.020), 0.96), (0.042, 0.018, 0.66),
                       m_iron, rot_deg=cart_rot, bevel=0.003)

    # Headboard (-X) and Tailgate (+X, intact in Repaired; lowered/missing in Ruined to show interior slatted bed!)
    end_xs = (-1.11, +1.11) if (not ruined) else (-1.11,)
    for end_x in end_xs:
        for ti, tz in enumerate(tier_zs):
            mb.add_box(wpos(end_x, 0.0, tz), (0.052, 1.24, 0.184), m_plank,
                       rot_deg=cart_rot, bevel=0.005, uv_rot90=True, plank_uv_idx=ti + 1)
        mb.add_box(wpos(end_x, 0.0, 1.28), (0.088, 1.30, 0.062), m_frame, rot_deg=cart_rot, bevel=0.006)
        out_x = end_x + (0.048 if end_x > 0 else -0.048)
        for ry_s in (-0.42, 0.0, +0.42):
            mb.add_box(wpos(out_x, ry_s, 0.96), (0.048, 0.076, 0.70), m_frame, rot_deg=cart_rot, bevel=0.005)

    # Bold Forged-Iron Corner L-Straps wrapping ALL 4 corners (top & bottom!) -> instant crisp silhouette!
    for ix in (-1, +1):
        for iy in (-1, +1):
            for cz_s in (0.72, 1.22):
                mb.add_box(wpos(ix * 1.135, iy * 0.625, cz_s), (0.14, 0.036, 0.075), m_iron, rot_deg=cart_rot, bevel=0.004)
                mb.add_box(wpos(ix * 1.145, iy * 0.565, cz_s), (0.036, 0.14, 0.075), m_iron, rot_deg=cart_rot, bevel=0.004)

    # 5. Pull Shafts + Cart Cargo
    if not ruined:
        for sy in (-0.40, +0.40):
            mb.add_beam(wpos(+1.05, sy, 0.56), wpos(+2.26, sy * 0.86, 0.12), 0.075, 0.075, m_frame, bevel=0.005)
            mb.add_box(wpos(+2.20, sy * 0.86, 0.14), (0.12, 0.085, 0.085), m_iron, rot_deg=cart_rot, bevel=0.004)
        add_framed_crate(mb, *wpos(-0.35, 0.04, 0.655), 0.78, 0.72, 0.58, yaw=wyaw + 6.0)
        mb.add_box(wpos(+0.48, -0.08, 0.81), (0.72, 0.46, 0.32), "forge_iron", rot_deg=(0, 0, wyaw - 4.0), bevel=0.008)
    else:
        # One broken short pull-shaft stub + one resting cleanly on ground (strictly clear of popped wheel!)
        mb.add_beam(wpos(+1.05, +0.40, 0.56), wpos(+1.78, +0.34, 0.18), 0.075, 0.075, m_frame, bevel=0.005)
        mb.add_beam(wpos(+1.05, -0.40, 0.56), wpos(+1.38, -0.38, 0.40), 0.075, 0.075, m_frame, bevel=0.005)
        # Weathered tilted wooden crate & toothed forged-iron spur gear resting inside the open collapsed cart bed!
        mb.add_box(wpos(-0.42, +0.06, 0.90), (0.68, 0.62, 0.50), m_wheel_wood, rot_deg=cart_rot, bevel=0.008)
        for cz_k in (0.68, 1.12):
            mb.add_box(wpos(-0.42, +0.06, cz_k), (0.71, 0.65, 0.05), m_iron, rot_deg=cart_rot, bevel=0.004)
        add_spur_gear(mb, wpos(+0.44, -0.06, 0.695), 0.25, 0.055, 16, m_iron, "Z")
