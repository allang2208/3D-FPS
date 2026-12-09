"""Blender 5.1 High-Poly Nanite Polar Heightmap + Flowstone Stalactite + Coopered Wood Builder (V4)
for Random Event #1: 「喀斯特滴水石泉 (karstMineralSpring)」

V4 Hero Craft Upgrades:
  1) High-Density Polar 3-Tier Travertine Basin (144 angular x 56 radial rings, smooth geological strata,
     deep dark wet mineral basin floor for rich emerald refraction, 0 perimeter spikes, 0 shoreline stair-steps).
  2) Organic Sculpted Karst Flowstone Overhang & 13-Stalactite Curtain (smooth=True high-res 44x48 arched
     flowstone canopy with vertical calcite drapery folds, horizontal rock cleavage steps, flared rear root,
     3 primary fluted dripstone-beaded hero stalactites + 6 mid curtains + 4 delicate soda-straw needles).
  3) Museum-Grade Coopered Oak Ladle & Hand-Hewn Marker Stake:
       - 14 distinct beveled vertical oak staves with clean wood-grain UVs & plank-to-plank variation
       - Extended rear stave ear flowing into an ergonomically curved tapered dipper handle w/ hanging eyelet & hemp loop
       - 2 true hollow beveled forged-iron barrel hoops with lapped seam tabs & 10 domed forged rivets
       - Hand-hewn 8-sided weathered oak marker stake with axe-cut beveled crown, stone-wedged base collar,
         5-turn braided hemp rope lashing + dangling knot tail, bolted forged-iron strap & scroll-tip S-hook
  4) Offline 16-Ray Fibonacci Hemisphere BVHTree Ambient Occlusion baked directly into Linear Vertex Color B!
  5) 4 Clean Permanent-Cook Material Slots (+0 MB new VRAM):
       0: KarstSpringRock -> M_CAV_KarstMineralSpringRock
       1: CooperedOak     -> M_CAV_KarstSpringWood   (4K T_HL_HandHewnTimber_{BC,N,ORM})
       2: ForgedIron      -> M_CAV_KarstSpringIron   (dark hammered wrought iron, zero salmon-pink!)
       3: HempRope        -> M_CAV_KarstSpringRope   (weathered braided natural hemp fiber)
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

OUT_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/KarstMineralSpring")

M_ROCK = 0  # KarstSpringRock -> M_CAV_KarstMineralSpringRock
M_WOOD = 1  # CooperedOak     -> M_CAV_KarstSpringWood
M_IRON = 2  # ForgedIron      -> M_CAV_KarstSpringIron
M_ROPE = 3  # HempRope        -> M_CAV_KarstSpringRope

# Pool & drip geometric constants (UE cm, +X = Front facing player, +Y = Right, +Z = Up)
POOL_CX = 10.0
POOL_CY = -2.0
POOL_RX = 42.0
POOL_RY = 37.5
WATER_Z = 24.0
SKIRT_Z = -8.5
HERO_DRIP_XY = (-8.0, -2.0)


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def fbm2(x: float, y: float, seed: float = 0.0) -> float:
    px, py = x + seed * 11.3, y - seed * 7.9
    n1 = math.sin(px * 0.048 + math.cos(py * 0.054 + 0.7))
    n2 = math.sin(py * 0.102 - math.cos(px * 0.094 - 1.3)) * 0.50
    n3 = math.sin((px + py) * 0.175 + math.cos((px - py) * 0.155)) * 0.26
    n4 = math.sin(px * 0.34 - py * 0.30 + math.cos(px * 0.26 + py * 0.38)) * 0.13
    n5 = math.sin(px * 0.68 + py * 0.61 - math.cos(px * 0.52 - py * 0.73)) * 0.06
    return (n1 + n2 + n3 + n4 + n5) / 1.95


def fbm3(p: Vector, seed: float = 0.0) -> float:
    x, y, z = p.x + seed * 9.7, p.y - seed * 5.3, p.z + seed * 13.1
    n1 = math.sin(x * 0.072 + math.cos(y * 0.078 + z * 0.064))
    n2 = math.sin(y * 0.155 - math.cos(z * 0.145 + x * 0.125)) * 0.48
    n3 = math.sin(z * 0.29 + math.cos(x * 0.26 - y * 0.23)) * 0.24
    n4 = math.sin((x - y) * 0.54 + math.cos(z * 0.58 + (x + y) * 0.42)) * 0.12
    return (n1 + n2 + n3 + n4) / 1.84


def ue_to_bl(x_cm: float, y_cm: float, z_cm: float) -> tuple[float, float, float]:
    return (x_cm * 0.01, -y_cm * 0.01, z_cm * 0.01)


def pool_lobe_scale(ang: float) -> float:
    return (
        1.0
        + 0.045 * math.sin(2.0 * ang + 0.35)
        + 0.032 * math.cos(3.0 * ang - 0.75)
        + 0.018 * math.sin(5.0 * ang + 0.20)
    )


def outer_lobe_scale(ang: float) -> float:
    rear_bulge = 0.26 * (max(0.0, -math.cos(ang)) ** 2.1)
    return (
        1.0
        + rear_bulge
        + 0.058 * math.cos(2.0 * ang - 0.30)
        + 0.046 * math.sin(3.0 * ang + 0.80)
        + 0.026 * math.cos(5.0 * ang - 0.55)
        + 0.015 * math.sin(7.0 * ang + 1.05)
    )


def polar_to_xy(r_norm: float, ang: float) -> tuple[float, float]:
    blend_out = smoothstep(1.00, 1.55, r_norm)
    lobe = pool_lobe_scale(ang) * (1.0 - blend_out) + outer_lobe_scale(ang) * blend_out
    cx = POOL_CX - 11.5 * blend_out
    cy = POOL_CY + 1.0 * blend_out
    rx = POOL_RX * r_norm * lobe
    ry = POOL_RY * r_norm * lobe
    return cx + rx * math.cos(ang), cy + ry * math.sin(ang)


def eval_polar_basin(r_norm: float, ang: float) -> tuple[float, float, float, float, float, float]:
    """High-detail geological 3-tier travertine heightmap with crisp sedimentary stratification."""
    x, y = polar_to_xy(r_norm, ang)
    n_rock = fbm2(x, y, seed=1.7)
    n_fine = fbm2(x * 2.1, y * 2.1, seed=4.3)
    n_step = fbm2(x * 0.85, y * 0.85, seed=8.1)

    r_step32 = 1.27 + 0.045 * n_step
    r_step21 = 1.63 + 0.055 * n_step
    r_skirt0 = 1.95 + 0.035 * n_step

    if r_norm < 0.85:
        u = r_norm / 0.85
        z_base = -12.5 + 21.0 * (u ** 2.30) + 1.5 * n_rock * (1.0 - 0.30 * u)
    elif r_norm < 1.00:
        t_wall = smoothstep(0.85, 1.00, r_norm)
        z_low = 8.5 + 1.1 * n_rock
        z_rim = 34.4 + 1.45 * n_rock + 0.70 * n_fine
        z_base = z_low * (1.0 - t_wall) + z_rim * t_wall
    else:
        h_t3 = 34.4 + 1.50 * n_rock + 0.72 * n_fine
        h_t2 = 21.0 + 1.75 * n_rock + 0.78 * n_fine
        h_t1 =  8.8 + 1.60 * n_rock + 0.68 * n_fine
        d32 = smoothstep(r_step32 - 0.045, r_step32 + 0.045, r_norm)
        d21 = smoothstep(r_step21 - 0.045, r_step21 + 0.045, r_norm)
        dsk = smoothstep(r_skirt0 - 0.038, 2.06, r_norm)
        z_terrace = h_t3 * (1.0 - d32) + h_t2 * d32
        z_terrace = z_terrace * (1.0 - d21) + h_t1 * d21
        # Crisp micro-sedimentary layering along the vertical step risers!
        riser_mask = (
            math.exp(-((r_norm - r_step32) / 0.035) ** 2)
            + math.exp(-((r_norm - r_step21) / 0.035) ** 2)
        )
        z_terrace += riser_mask * (0.95 * math.sin(z_terrace * 0.95 + n_rock * 2.5))
        z_base = z_terrace * (1.0 - dsk) + SKIRT_Z * dsk

    # Broad seamless rear buttress swell ONLY behind pool rim (r > 1.04, -X side)
    rear_ang_w = smoothstep(0.20, 0.94, -math.cos(ang))
    rear_rad_w = smoothstep(1.03, 1.24, r_norm) * (1.0 - smoothstep(1.80, 2.04, r_norm))
    rear_lift = rear_ang_w * rear_rad_w
    z_base += rear_lift * (20.5 + 3.8 * n_rock)

    # Flatten natural pale travertine shelf for the coopered oak ladle on Front-Right Tier 3 coping (+37.5, +30.0)
    d_ladle = math.hypot(x - 37.5, y - 30.0)
    w_ladle = (1.0 - smoothstep(6.0, 15.0, d_ladle)) * smoothstep(0.98, 1.05, r_norm) * (1.0 - smoothstep(1.24, 1.32, r_norm))
    z_base = z_base * (1.0 - w_ladle * 0.86) + 34.4 * (w_ladle * 0.86)

    # Vertex Colors:
    # VC.r: 0.04=deep dark submerged mineral floor (STRICTLY inside pool r<1.04!), 0.30=wet waterline, 0.50=cool karst limestone, 0.96=pale travertine coping
    in_pool = 1.0 - smoothstep(0.95, 1.06, r_norm)
    submerged = (1.0 - smoothstep(WATER_Z - 6.0, WATER_Z + 1.5, z_base)) * in_pool
    waterline = (1.0 - smoothstep(WATER_Z - 1.0, WATER_Z + 4.5, z_base)) * in_pool
    trav_t3 = smoothstep(0.98, 1.05, r_norm) * (1.0 - smoothstep(r_step32 - 0.02, r_step32 + 0.07, r_norm)) * (1.0 - rear_lift * 0.65)
    trav_t2 = smoothstep(r_step32 + 0.04, r_step32 + 0.14, r_norm) * (1.0 - smoothstep(r_step21 - 0.02, r_step21 + 0.07, r_norm)) * 0.62 * (1.0 - rear_lift * 0.60)
    vc_r = clamp(0.49 + 0.47 * max(trav_t3, trav_t2) - 0.34 * waterline - 0.28 * submerged + 0.06 * n_rock, 0.03, 0.98)

    # VC.g: lush damp subterranean olive cave moss clinging to outer horizontal strata ledges & rear damp buttress
    moss_t2 = smoothstep(r_step32 - 0.01, r_step32 + 0.11, r_norm) * (1.0 - smoothstep(r_step21 - 0.04, r_step21 + 0.05, r_norm))
    moss_t1 = smoothstep(r_step21 - 0.01, r_step21 + 0.11, r_norm) * (1.0 - smoothstep(r_skirt0 - 0.06, r_skirt0 + 0.02, r_norm))
    moss_rear = rear_lift * 0.92
    moss_raw = max(moss_t2 * 0.68, moss_t1 * 0.94, moss_rear) * (0.60 + 0.48 * n_rock)
    vc_g = clamp(moss_raw * smoothstep(1.05, 1.21, r_norm), 0.0, 1.0)

    # Base AO (later multiplied with true 16-ray BVH hemisphere AO!)
    vc_b = clamp(0.45 + 0.55 * smoothstep(0.18, 0.96, r_norm), 0.32, 1.0)
    return x, y, z_base, vc_r, vc_g, vc_b


def build_polar_basin_bmesh(bm: bmesh.types.BMesh):
    """High-res watertight 144x56 concentric polar travertine basin + flat bottom cap."""
    uv_lay = bm.loops.layers.uv.verify()
    col_lay = bm.loops.layers.color.verify()

    # Dense radial spacing around shoreline & step cliff edges for Nanite-crisp geological strata!
    r_samples = [
        0.04, 0.10, 0.18, 0.27, 0.36, 0.46, 0.56, 0.65, 0.73, 0.80, 0.85,
        0.88, 0.905, 0.928, 0.950, 0.972, 0.992, 1.012, 1.038, 1.072,
        1.11, 1.15, 1.19, 1.22, 1.245, 1.268, 1.29, 1.312, 1.338, 1.372,
        1.415, 1.46, 1.505, 1.545, 1.58, 1.608, 1.632, 1.656, 1.682, 1.712,
        1.748, 1.788, 1.83, 1.87, 1.908, 1.942, 1.975, 2.008, 2.042, 2.08,
    ]
    n_th = 144
    n_rad = len(r_samples)

    cx0, cy0, cz0, vr0, vg0, vb0 = eval_polar_basin(0.0, 0.0)
    v_center = bm.verts.new(ue_to_bl(cx0, cy0, cz0))
    vc_center = (vr0, vg0, vb0, 1.0)

    rings, ring_vcs = [], []
    for r in r_samples:
        rv, rvc = [], []
        for ith in range(n_th):
            ang = math.tau * ith / float(n_th)
            x, y, z, vr, vg, vb = eval_polar_basin(r, ang)
            rv.append(bm.verts.new(ue_to_bl(x, y, z)))
            rvc.append((vr, vg, vb, 1.0))
        rings.append(rv)
        ring_vcs.append(rvc)

    for ith in range(n_th):
        inext = (ith + 1) % n_th
        f = bm.faces.new((v_center, rings[0][inext], rings[0][ith]))
        f.material_index = M_ROCK
        f.smooth = True
        for lp, vc_p in zip(f.loops, (vc_center, ring_vcs[0][inext], ring_vcs[0][ith])):
            co = lp.vert.co
            lp[uv_lay].uv = (co.x * 1.1, co.y * 1.1)
            lp[col_lay] = vc_p

    for ir in range(n_rad - 1):
        for ith in range(n_th):
            inext = (ith + 1) % n_th
            f = bm.faces.new((rings[ir][ith], rings[ir][inext], rings[ir + 1][inext], rings[ir + 1][ith]))
            f.material_index = M_ROCK
            f.smooth = True
            vcs = (ring_vcs[ir][ith], ring_vcs[ir][inext], ring_vcs[ir + 1][inext], ring_vcs[ir + 1][ith])
            for lp, vc_p in zip(f.loops, vcs):
                co = lp.vert.co
                lp[uv_lay].uv = (co.x * 1.1, co.y * 1.1)
                lp[col_lay] = vc_p

    v_bot_center = bm.verts.new(ue_to_bl(-1.0, -1.0, SKIRT_Z))
    outer_ring = rings[-1]
    for ith in range(n_th):
        inext = (ith + 1) % n_th
        f = bm.faces.new((outer_ring[ith], outer_ring[inext], v_bot_center))
        f.material_index = M_ROCK
        f.smooth = False
        for lp in f.loops:
            co = lp.vert.co
            lp[uv_lay].uv = (co.x * 1.1, co.y * 1.1)
            lp[col_lay] = (0.30, 0.0, 0.42, 1.0)


def catmull_rom_resample(ctrl_pts: list[Vector], ctrl_rads: list[tuple[float, float]], n_out: int):
    """Smooth Catmull-Rom interpolation of spine points & elliptical radii for ultra-organic karst profiles."""
    m = len(ctrl_pts)
    out_pts, out_rads = [], []
    for i in range(n_out):
        u = (i / float(max(1, n_out - 1))) * (m - 1)
        idx = min(m - 2, int(u))
        t = u - idx
        p0 = ctrl_pts[max(0, idx - 1)]
        p1 = ctrl_pts[idx]
        p2 = ctrl_pts[min(m - 1, idx + 1)]
        p3 = ctrl_pts[min(m - 1, idx + 2)]
        t2, t3 = t * t, t * t * t
        pt = 0.5 * (
            (2.0 * p1)
            + (-p0 + p2) * t
            + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
            + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
        )
        r1 = ctrl_rads[idx]
        r2 = ctrl_rads[min(m - 1, idx + 1)]
        s = t * t * (3.0 - 2.0 * t)
        rx = r1[0] * (1.0 - s) + r2[0] * s
        ry = r1[1] * (1.0 - s) + r2[1] * s
        out_pts.append(pt)
        out_rads.append((rx, ry))
    return out_pts, out_rads


def add_sculpted_karst_flowstone_and_stalactites(bm: bmesh.types.BMesh):
    """Sculpts a TRUE high-poly Nanite overhanging karst flowstone arch + 13 clustered fluted stalactite fangs
    with vertical calcareous drapery folds, dripstone bead rings, and smooth stratified limestone ledges!"""
    uv_lay = bm.loops.layers.uv.verify()
    col_lay = bm.loops.layers.color.verify()

    def build_highpoly_karst_form(
        ctrl_pts,
        ctrl_rads,
        n_rings: int,
        n_seg: int,
        seed: float,
        mode: str = "spire",
    ):
        spine_pts, rad_list = catmull_rom_resample(ctrl_pts, ctrl_rads, n_rings)
        tmp = bmesh.new()
        rings = []
        n_r = len(spine_pts)

        # Parallel-transport orthonormal frame along spine (zero twist pinching!)
        tang0 = (spine_pts[1] - spine_pts[0]).normalized()
        ref = Vector((0.0, 1.0, 0.0)) if abs(tang0.y) < 0.85 else Vector((1.0, 0.0, 0.0))
        side = tang0.cross(ref).normalized()
        fwd = side.cross(tang0).normalized()

        for ir, (pt_u, (rx, ry)) in enumerate(zip(spine_pts, rad_list)):
            t = ir / max(1.0, float(n_r - 1))
            if ir == 0:
                tang = (spine_pts[1] - spine_pts[0]).normalized()
            elif ir == n_r - 1:
                tang = (spine_pts[-1] - spine_pts[-2]).normalized()
            else:
                tang = (spine_pts[ir + 1] - spine_pts[ir - 1]).normalized()
            # Re-orthogonalize frame gently
            side = (side - tang * side.dot(tang)).normalized()
            fwd = side.cross(tang).normalized()

            ring = []
            for k in range(n_seg):
                ang = math.tau * k / float(n_seg)
                ca, sa = math.cos(ang), math.sin(ang)
                local_off = fwd * (ca * rx) + side * (sa * ry)
                p = pt_u + local_off

                if mode == "stalactite":
                    # Authentic karst stalactite:
                    # 1) Deep vertical calcareous flutes (5-fold + 9-fold + fine 15-fold drip channels)
                    flute = (
                        1.0
                        + 0.16 * math.cos(ang * 5.0 + seed)
                        + 0.09 * math.sin(ang * 9.0 - seed * 1.9)
                        + 0.045 * math.cos(ang * 15.0 + p.z * 0.12 + seed)
                    )
                    # 2) Organic horizontal calcitic dripstone bead rings (thickening nodes along vertical fall!)
                    bead_env = math.sin(t * math.pi) ** 0.7
                    beads = 1.0 + bead_env * (
                        0.11 * math.sin(t * 21.0 + seed * 1.7) ** 3
                        + 0.07 * math.cos(t * 36.0 - seed)
                    )
                    # 3) Subtle organic mineral wobble
                    nf = fbm3(p * 1.4, seed) * 0.06
                    p = pt_u + local_off * (flute * beads + nf)
                elif mode == "canopy":
                    # Overhanging flowstone hood: downward-draping calcite curtain ribs + stepped sedimentary rock ledges!
                    nf = fbm3(p, seed)
                    drapery = 0.14 * math.sin(ang * 7.0 + nf * 1.8) + 0.08 * math.cos(ang * 13.0 - p.z * 0.15)
                    strata = 0.11 * math.sin(p.z * 0.34 + nf * 2.1)
                    # Sag underside subtly downward toward pool so stalactite roots melt in seamlessly
                    sag_z = -4.2 * max(0.0, -ca) * math.sin(t * math.pi) * (0.7 + 0.3 * math.cos(ang * 6.0 + seed))
                    p = pt_u + local_off * (1.0 + drapery + strata + 0.15 * nf) + Vector((0.0, 0.0, sag_z))
                else:
                    # Main arched karst spire & flanking stratified flowstone ribs:
                    # Horizontal geological limestone ledges + vertical water-carved flowstone flutes!
                    nf = fbm3(p, seed)
                    strata_step = math.sin(p.z * 0.28 + nf * 2.0)
                    strata_crisp = 0.11 * (strata_step + 0.35 * math.sin(strata_step * 3.0))
                    flutes = 0.10 * math.cos(ang * 6.0 + nf * 1.5) + 0.05 * math.sin(ang * 11.0 - seed)
                    # Subtle craggy ridge spine along top/back crest without giant flat low-poly chunks
                    crag = 0.16 * nf + 0.06 * fbm3(p * 2.3, seed + 5.1)
                    # Taper displacement gently near peak tip so tip stays crisp & natural
                    tip_fade = 1.0 - 0.55 * smoothstep(0.84, 1.0, t)
                    p = pt_u + local_off * (1.0 + (strata_crisp + flutes + crag) * tip_fade)
                ring.append(tmp.verts.new(ue_to_bl(p.x, p.y, p.z)))
            rings.append(ring)

        for ir in range(n_r - 1):
            r0, r1 = rings[ir], rings[ir + 1]
            for k in range(n_seg):
                kn = (k + 1) % n_seg
                f = tmp.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
                f.smooth = True
        v_bot = tmp.verts.new(ue_to_bl(*spine_pts[0]))
        v_top = tmp.verts.new(ue_to_bl(*spine_pts[-1]))
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            f0 = tmp.faces.new((rings[0][kn], rings[0][k], v_bot))
            f1 = tmp.faces.new((rings[-1][k], rings[-1][kn], v_top))
            f0.smooth = True
            f1.smooth = True

        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
        tmp.normal_update()

        vmap = {v.index: bm.verts.new(v.co) for v in tmp.verts}
        for f in tmp.faces:
            nf = bm.faces.new([vmap[v.index] for v in f.verts])
            nf.material_index = M_ROCK
            nf.smooth = True
            n = f.normal
            for lp in nf.loops:
                co = lp.vert.co
                z_cm = co.z * 100.0
                lp[uv_lay].uv = (co.x * 1.25 + co.y * 0.85, co.z * 1.25)
                if mode == "stalactite":
                    # Pale creamy-grey calcite flowstone with wet glistening tips & subtle moss only near upper root!
                    tip_calcite = clamp(1.0 - (z_cm - 70.0) / 48.0, 0.0, 1.0)
                    vc_r = 0.58 + 0.34 * tip_calcite
                    vc_g = clamp((z_cm - 106.0) / 22.0, 0.0, 0.22)
                    vc_b = 0.78 + 0.20 * tip_calcite
                else:
                    # Cool karst limestone strata: natural pale limestone crest + damp moss on upward shoulders
                    # (Keep underside moderately lit >= 0.44 so consumed state never goes pitch black!)
                    up_moss = clamp((n.z - 0.36) * 1.5, 0.0, 1.0) * (1.0 - smoothstep(68.0, 108.0, z_cm))
                    pale_strata = smoothstep(96.0, 148.0, z_cm) * 0.28 + clamp(n.z * 0.14, 0.0, 0.14)
                    vc_r = clamp(0.48 + pale_strata, 0.36, 0.90)
                    vc_g = clamp(up_moss * 0.80, 0.0, 0.85)
                    vc_b = clamp(0.74 + 0.24 * clamp(z_cm / 145.0, 0.0, 1.0), 0.56, 1.0)
                lp[col_lay] = (vc_r, vc_g, vc_b, 1.0)
        tmp.free()

    # 1) Main High-Res Arching Karst Spire rooted cleanly behind pool rim (X=-74..-52 -> graceful arch -> jagged peak at Z=150)
    main_ctrl = [
        Vector((-73.0, -2.0,   4.0)),
        Vector((-69.0, -2.0,  26.0)),
        Vector((-62.5, -2.5,  50.0)),
        Vector((-53.0, -2.5,  74.0)),
        Vector((-41.5, -2.0,  96.0)),
        Vector((-28.5, -2.0, 114.0)),
        Vector((-17.5, -2.0, 125.0)),
        Vector((-21.0, -2.0, 138.0)),
        Vector((-27.5, -2.0, 150.0)),
    ]
    main_rads = [
        (21.0, 31.0),
        (19.0, 27.5),
        (17.0, 24.0),
        (15.5, 21.5),
        (16.0, 20.5),
        (17.5, 21.0),
        (16.0, 18.0),
        (11.0, 11.5),
        ( 2.8,  3.0),
    ]
    build_highpoly_karst_form(main_ctrl, main_rads, n_rings=44, n_seg=48, seed=3.1, mode="spire")

    # 2) Layered Rear Limestone Spine Fin & Asymmetric Flanking Flowstone Buttresses (seamless transition into rear mound!)
    back_ctrl = [
        Vector((-83.0, -1.5,   2.0)),
        Vector((-76.5, -2.0,  32.0)),
        Vector((-68.0, -2.0,  62.0)),
        Vector((-56.5, -2.0,  90.0)),
        Vector((-44.0, -2.0, 112.0)),
        Vector((-36.5, -2.0, 128.0)),
    ]
    back_rads = [(16.0, 22.0), (14.5, 19.0), (12.0, 15.5), (9.5, 11.5), (6.5, 7.5), (2.2, 2.5)]
    build_highpoly_karst_form(back_ctrl, back_rads, n_rings=28, n_seg=32, seed=5.4, mode="spire")

    for side_y, sy_seed, top_z in ((-23.0, 7.2, 102.0), (19.0, 11.4, 96.0)):
        rib_ctrl = [
            Vector((-70.0, side_y * 1.10,   4.0)),
            Vector((-64.0, side_y * 0.96,  28.0)),
            Vector((-56.0, side_y * 0.82,  54.0)),
            Vector((-46.0, side_y * 0.64,  78.0)),
            Vector((-35.0, side_y * 0.44, top_z)),
        ]
        rib_rads = [(14.5, 14.0), (13.0, 12.2), (10.5, 9.8), (7.8, 7.2), (2.5, 2.5)]
        build_highpoly_karst_form(rib_ctrl, rib_rads, n_rings=24, n_seg=28, seed=sy_seed, mode="spire")

    # 3) Sweeping Calcite Flowstone Canopy Hood arching cleanly over the rear pool to birth the stalactite curtain!
    canopy_ctrl = [
        Vector((-42.0, -2.0, 110.0)),
        Vector((-28.0, -2.0, 120.0)),
        Vector((-14.0, -2.0, 121.0)),
        Vector(( -4.0, -2.0, 116.5)),
        Vector((  2.5, -2.0, 111.5)),
    ]
    canopy_rads = [(13.5, 22.5), (14.5, 22.0), (13.0, 18.5), (8.5, 13.0), (3.2, 5.2)]
    build_highpoly_karst_form(canopy_ctrl, canopy_rads, n_rings=26, n_seg=36, seed=19.3, mode="canopy")

    # 4) 13 Clustered Multi-Scale Karst Stalactites (3 Primary Fangs + 6 Mid Flowstone Curtains + 4 Fine Soda-Straw Needles!)
    #    Format: (x, y, z_top, z_tip, r_root_cm, power_taper, seed, n_rings, n_seg)
    stal_specs = [
        # --- 3 Primary Fluted Hero Stalactites (broad flared flowstone root + calcitic dripstone rings!) ---
        (HERO_DRIP_XY[0], HERO_DRIP_XY[1], 122.0, 69.5, 7.2, 1.32, 21.1, 30, 24),  # Hero longest center fang!
        (-19.5, -13.5,                     120.0, 74.5, 6.4, 1.28, 23.7, 28, 22),  # Primary left fang
        (-18.0,  10.8,                     119.5, 77.5, 6.0, 1.28, 27.3, 28, 22),  # Primary right fang
        # --- 6 Mid-Scale Fused Curtain Stalactites ---
        (-13.5,  -7.5,                     121.0, 81.5, 4.8, 1.22, 31.4, 22, 18),
        (-12.5,   4.8,                     120.5, 83.0, 4.6, 1.22, 35.8, 22, 18),
        ( -2.0,  -9.2,                     116.0, 85.0, 4.2, 1.20, 39.2, 20, 18),
        ( -2.8,   6.2,                     115.5, 87.5, 4.0, 1.20, 43.6, 20, 18),
        (-28.5,  -2.5,                     116.5, 80.5, 5.4, 1.25, 47.1, 22, 18),
        (-27.0, -16.8,                     114.0, 86.0, 4.4, 1.22, 51.9, 20, 18),
        # --- 4 Delicate Fine Soda-Straw / Secondary Calcite Needles (razor-crisp natural cave silhouette!) ---
        ( -6.5, -13.2,                     116.0, 91.0, 2.3, 1.15, 55.3, 16, 14),
        ( -7.8,   9.5,                     115.5, 92.5, 2.1, 1.15, 59.7, 16, 14),
        (-23.5,  14.2,                     114.5, 89.0, 2.8, 1.18, 63.2, 16, 14),
        (  0.5,  -1.8,                     113.5, 94.0, 2.4, 1.15, 67.8, 16, 14),
    ]
    for sx, sy, z_top, z_tip, r0, pwr, s_sd, nr, ns in stal_specs:
        ctrl_p, ctrl_r = [], []
        n_ctrl = 7
        for i in range(n_ctrl):
            t = i / float(n_ctrl - 1)
            pz = z_top * (1.0 - t) + z_tip * t
            # Organic subtle gravity-plumb bend while keeping hero drip tip strictly at (sx, sy)
            wob = 0.0 if i in (0, n_ctrl - 1) else math.sin(t * math.pi) * 0.70
            ctrl_p.append(Vector((sx + wob * math.cos(s_sd), sy + wob * math.sin(s_sd), pz)))
            # Flared concave flowstone bell-root at top (t < 0.22), sleek tapering calcite fang below!
            flare = 1.0 + 0.42 * ((1.0 - smoothstep(0.0, 0.24, t)) ** 2)
            rr = max(0.32, r0 * flare * ((1.0 - t) ** pwr))
            ctrl_r.append((rr, rr * (0.90 + 0.08 * math.sin(s_sd))))
        build_highpoly_karst_form(ctrl_p, ctrl_r, n_rings=nr, n_seg=ns, seed=s_sd, mode="stalactite")

    # 5) Subtle Eroded Stratified Karst Ledges nestled organically ONLY into the rear buttress & base crevices
    #    (High-res 28-segment smooth weathered slabs — ZERO angular 12-gon pancakes sticking out of the rim!)
    def add_eroded_ledge(center_u, size_u, yaw_deg, pitch_deg, roll_deg, seed, vc_r, vc_g):
        tmp = bmesh.new()
        n_s = 28
        hx, hy, hz = size_u[0] * 0.5, size_u[1] * 0.5, size_u[2] * 0.5
        layers = [(-1.0, 1.05), (-0.35, 1.08), (0.25, 1.02), (0.85, 0.90), (1.0, 0.72)]
        l_rings = []
        for iz, (zf, r_mul) in enumerate(layers):
            rg = []
            for k in range(n_s):
                ang = math.tau * k / float(n_s)
                ca, sa = math.cos(ang), math.sin(ang)
                irreg = (
                    1.0
                    + 0.13 * math.sin(2.0 * ang + seed)
                    + 0.09 * math.cos(3.0 * ang - seed * 1.6)
                    + 0.05 * math.sin(5.0 * ang + seed * 0.7)
                    + 0.03 * math.cos(7.0 * ang + iz * 1.1)
                )
                z_wob = 0.65 * math.sin(ang * 3.0 + seed) * (0.5 + 0.5 * abs(zf))
                rg.append(tmp.verts.new((hx * r_mul * irreg * ca * 0.01, -hy * r_mul * irreg * sa * 0.01, (hz * zf + z_wob) * 0.01)))
            l_rings.append(rg)
        c_top = tmp.verts.new((0.0, 0.0, (hz + 0.5) * 0.01))
        c_bot = tmp.verts.new((0.0, 0.0, -hz * 0.01))
        for iz in range(len(layers) - 1):
            for k in range(n_s):
                kn = (k + 1) % n_s
                f = tmp.faces.new((l_rings[iz][k], l_rings[iz][kn], l_rings[iz + 1][kn], l_rings[iz + 1][k]))
                f.smooth = True
        for k in range(n_s):
            kn = (k + 1) % n_s
            f1 = tmp.faces.new((l_rings[-1][k], l_rings[-1][kn], c_top))
            f2 = tmp.faces.new((l_rings[0][kn], l_rings[0][k], c_bot))
            f1.smooth = True
            f2.smooth = True
        m = (
            Matrix.Translation(ue_to_bl(*center_u))
            @ Matrix.Rotation(math.radians(-yaw_deg), 4, "Z")
            @ Matrix.Rotation(math.radians(pitch_deg), 4, "Y")
            @ Matrix.Rotation(math.radians(roll_deg), 4, "X")
        )
        bmesh.ops.transform(tmp, matrix=m, verts=tmp.verts)
        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
        tmp.normal_update()
        vmap = {v.index: bm.verts.new(v.co) for v in tmp.verts}
        for f in tmp.faces:
            nf = bm.faces.new([vmap[v.index] for v in f.verts])
            nf.material_index = M_ROCK
            nf.smooth = True
            up_w = clamp((f.normal.z - 0.35) * 1.5, 0.0, 1.0)
            for lp in nf.loops:
                co = lp.vert.co
                lp[uv_lay].uv = (co.x * 1.25 + co.y * 0.65, co.z * 1.25)
                lp[col_lay] = (clamp(vc_r + 0.14 * up_w, 0.25, 0.90), clamp(vc_g * up_w, 0.0, 0.85), clamp(0.75 + 0.22 * up_w, 0.48, 1.0), 1.0)
        tmp.free()

    rear_ledges = [
        ((-50.0, -24.0, 39.0), (34.0, 26.0,  8.5),  16.0,  5.0, -4.0, 1.4, 0.56, 0.58),
        ((-52.0,  18.0, 38.0), (32.0, 24.0,  8.0), -14.0,  4.0,  5.0, 2.8, 0.54, 0.60),
        ((-42.0,  -2.0, 42.5), (24.0, 30.0,  7.0),   3.0,  7.0,  0.0, 4.1, 0.60, 0.62),
        ((-30.0, -44.0, 32.5), (28.0, 20.0,  6.5),  28.0, -2.0, -4.0, 5.7, 0.64, 0.42),
    ]
    for c_u, s_u, yd, pd, rd, sd, vr, vg in rear_ledges:
        add_eroded_ledge(c_u, s_u, yd, pd, rd, sd, vr, vg)


def copy_tmp_to_bm(bm, tmp, mat_idx, smooth=True, uv_fn=None, vc_fn=None):
    uv_lay = bm.loops.layers.uv.verify()
    col_lay = bm.loops.layers.color.verify()
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    tmp.normal_update()
    vmap = {}
    orig_of = {}
    for v in tmp.verts:
        nv = bm.verts.new(v.co)
        vmap[v.index] = nv
        orig_of[nv] = v
    for f in tmp.faces:
        nf = bm.faces.new([vmap[v.index] for v in f.verts])
        nf.material_index = mat_idx
        nf.smooth = smooth
        for lp in nf.loops:
            ov = orig_of.get(lp.vert, lp.vert)
            lp[uv_lay].uv = uv_fn(lp, f, ov) if uv_fn else (lp.vert.co.x * 2.5, lp.vert.co.z * 2.5)
            lp[col_lay] = vc_fn(lp, f) if vc_fn else (0.55, 0.50, 0.90, 1.0)
    tmp.free()


def add_swept_tube(bm, pts_u, rads_cm, n_seg, mat_idx, uv_u_scale=1.0, uv_v_scale=1.0, smooth=True, vc_val=(0.55, 0.5, 0.9, 1.0), cap_ends=True):
    """Sweeps a clean smooth tube along UE-space spine pts_u with per-station radius & clean longitudinal UVs."""
    tmp = bmesh.new()
    rings = []
    n_p = len(pts_u)
    tang0 = (pts_u[1] - pts_u[0]).normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(tang0.z) < 0.85 else Vector((1.0, 0.0, 0.0))
    side = tang0.cross(ref).normalized()
    up = side.cross(tang0).normalized()

    arc_s = [0.0]
    for i in range(1, n_p):
        arc_s.append(arc_s[-1] + (pts_u[i] - pts_u[i - 1]).length)

    for i, (pt, rr) in enumerate(zip(pts_u, rads_cm)):
        tang = (pts_u[min(n_p - 1, i + 1)] - pts_u[max(0, i - 1)]).normalized()
        side = (side - tang * side.dot(tang)).normalized()
        up = side.cross(tang).normalized()
        rx, ry = rr if isinstance(rr, tuple) else (rr, rr)
        ring = []
        for k in range(n_seg):
            ang = math.tau * k / float(n_seg)
            p = pt + side * (math.cos(ang) * rx) + up * (math.sin(ang) * ry)
            ring.append(tmp.verts.new(ue_to_bl(p.x, p.y, p.z)))
        rings.append(ring)

    v_meta = {}
    for i in range(n_p):
        for k in range(n_seg):
            v_meta[rings[i][k]] = (k / float(n_seg) * uv_u_scale, arc_s[i] * 0.05 * uv_v_scale)

    for i in range(n_p - 1):
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            tmp.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
    if cap_ends:
        v_s = tmp.verts.new(ue_to_bl(*pts_u[0]))
        v_e = tmp.verts.new(ue_to_bl(*pts_u[-1]))
        v_meta[v_s] = (0.5, 0.0)
        v_meta[v_e] = (0.5, arc_s[-1] * 0.05 * uv_v_scale)
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            tmp.faces.new((rings[0][kn], rings[0][k], v_s))
            tmp.faces.new((rings[-1][k], rings[-1][kn], v_e))

    copy_tmp_to_bm(
        bm, tmp, mat_idx, smooth=smooth,
        uv_fn=lambda lp, f, ov: v_meta.get(ov, (0.5, 0.5)),
        vc_fn=lambda lp, f: vc_val,
    )


def add_coopered_oak_ladle_and_marker_stake(bm: bmesh.types.BMesh):
    """Crafts museum-grade medieval mine wooden decorative props:
       1) 14-Stave Coopered Oak Water Ladle (individual beveled staves + curved ergonomic handle ear w/ eyelet +
          braided hemp wrist loop + 2 riveted forged-iron barrel hoops w/ overlapping lapped seam tabs!)
       2) Hand-Hewn 8-Sided Weathered Oak Marker Stake (axe-faceted crown, stone-wedged pebble base collar,
          5-turn braided hemp rope lashing + knot tail, bolted forged-iron collar strap & articulated scroll S-hook!)
    """
    # =========================================================================
    # 1) 14-STAVE COOPERED OAK WATER LADLE resting on Front-Right Tier 3 Rim (+37.5, +30.0)
    # =========================================================================
    lx, ly = 37.5, 30.0
    z0 = 34.0  # flush on flattened travertine shelf Z=34.4 (-0.4 cm seated, zero hover!)

    n_staves = 14
    r_bot = 6.2
    r_top = 7.7
    thick = 1.05
    h_cup = 10.2
    handle_ang = math.radians(-42.0)  # points cleanly along Front-Right stone rim toward (+X, -Y) away from stake!

    # 1A) 14 individual beveled curved oak staves (distinct plank seams + subtle plank tint variation!)
    for idx in range(n_staves):
        a_mid = handle_ang + math.tau * idx / float(n_staves)
        # Leave a crisp 0.14 cm beveled plank gap between staves so Nanite captures real coopered grooves!
        half_da = (math.tau / float(n_staves)) * 0.475
        is_ear = (idx == 0)
        h_here = h_cup + (0.0 if not is_ear else 2.2) + 0.18 * math.sin(idx * 2.7)
        tint_r = clamp(0.62 + 0.16 * math.sin(idx * 3.1 + 0.5), 0.42, 0.84)

        tmp = bmesh.new()
        z_steps = [0.0, 0.18, 0.55, 0.88, 1.0]
        # 6-point cross-section per stave (chamfered outer/inner corners!)
        a_prof = [-half_da, -half_da * 0.82, 0.0, half_da * 0.82, half_da]
        rings = []
        v_uv = {}
        for iz, zf in enumerate(z_steps):
            zz = z0 + h_here * zf
            # Slight barrel belly swell at mid-height
            belly = 0.25 * math.sin(zf * math.pi)
            ro = r_bot * (1.0 - zf) + r_top * zf + belly
            ri = ro - thick
            # Taper outer stave ear smoothly at top when idx==0
            ang_shrink = (1.0 - 0.28 * smoothstep(0.75, 1.0, zf)) if is_ear else 1.0
            rg = []
            # Outer arc (left -> right)
            for j, da in enumerate(a_prof):
                a = a_mid + da * ang_shrink
                bevel_r = -0.14 if j in (0, 4) else 0.0
                v = tmp.verts.new(ue_to_bl(lx + (ro + bevel_r) * math.cos(a), ly + (ro + bevel_r) * math.sin(a), zz))
                v_uv[v] = (idx * 0.42 + (j / 4.0) * 0.34, zf * 1.15)
                rg.append(v)
            # Inner arc (right -> left)
            for j in range(len(a_prof) - 1, -1, -1):
                da = a_prof[j]
                a = a_mid + da * ang_shrink
                bevel_r = 0.10 if j in (0, 4) else 0.0
                v = tmp.verts.new(ue_to_bl(lx + (ri + bevel_r) * math.cos(a), ly + (ri + bevel_r) * math.sin(a), zz))
                v_uv[v] = (idx * 0.42 + (j / 4.0) * 0.34 + 0.5, zf * 1.15)
                rg.append(v)
            rings.append(rg)

        m_p = len(rings[0])
        for iz in range(len(z_steps) - 1):
            for j in range(m_p):
                jn = (j + 1) % m_p
                tmp.faces.new((rings[iz][j], rings[iz][jn], rings[iz + 1][jn], rings[iz + 1][j]))
        # Cap bottom & top ends of stave cleanly
        c_b = tmp.verts.new(ue_to_bl(lx + (r_bot - thick * 0.5) * math.cos(a_mid), ly + (r_bot - thick * 0.5) * math.sin(a_mid), z0))
        c_t = tmp.verts.new(ue_to_bl(lx + (r_top - thick * 0.5) * math.cos(a_mid), ly + (r_top - thick * 0.5) * math.sin(a_mid), z0 + h_here))
        v_uv[c_b] = (idx * 0.19 + 0.07, 0.0)
        v_uv[c_t] = (idx * 0.19 + 0.07, 0.55)
        for j in range(m_p):
            jn = (j + 1) % m_p
            tmp.faces.new((rings[0][jn], rings[0][j], c_b))
            tmp.faces.new((rings[-1][j], rings[-1][jn], c_t))

        def stave_vc(lp, f, tr=tint_r):
            px_u = lp.vert.co.x * 100.0
            py_u = -lp.vert.co.y * 100.0
            pz_u = lp.vert.co.z * 100.0
            r_loc = math.hypot(px_u - lx, py_u - ly)
            wet_in = 0.28 if (r_loc < r_top - 0.55 and pz_u < z0 + 6.5) else 0.0
            return (clamp(tr - wet_in, 0.18, 0.88), 0.35 if wet_in > 0 else 0.0, 0.92, 1.0)

        copy_tmp_to_bm(bm, tmp, M_WOOD, smooth=False, uv_fn=lambda lp, f, ov: v_uv.get(ov, (0.5, 0.5)), vc_fn=stave_vc)

    # 1B) Recessed Planked Wooden Bucket Bottom Disc (inside staves, damp dark wet oak!)
    tmp_bot = bmesh.new()
    n_b = 20
    v_bb, v_bt = [], []
    for k in range(n_b):
        ang = math.tau * k / float(n_b)
        ca, sa = math.cos(ang), math.sin(ang)
        v_bb.append(tmp_bot.verts.new(ue_to_bl(lx + 5.55 * ca, ly + 5.55 * sa, z0 + 0.3)))
        v_bt.append(tmp_bot.verts.new(ue_to_bl(lx + 5.65 * ca, ly + 5.65 * sa, z0 + 1.8)))
    cb0 = tmp_bot.verts.new(ue_to_bl(lx, ly, z0 + 0.3))
    ct0 = tmp_bot.verts.new(ue_to_bl(lx, ly, z0 + 1.8))
    for k in range(n_b):
        kn = (k + 1) % n_b
        tmp_bot.faces.new((v_bb[k], v_bb[kn], v_bt[kn], v_bt[k]))
        tmp_bot.faces.new((v_bt[k], v_bt[kn], ct0))
        tmp_bot.faces.new((v_bb[kn], v_bb[k], cb0))
    copy_tmp_to_bm(
        bm, tmp_bot, M_WOOD, smooth=False,
        uv_fn=lambda lp, f, ov: (lp.vert.co.x * 5.0, lp.vert.co.y * 5.0),
        vc_fn=lambda lp, f: (0.28, 0.55, 0.72, 1.0),
    )

    # 1C) Flat-Carved Weathered Wooden Dipper Handle resting naturally along the pale stone coping!
    hx_dir, hy_dir = math.cos(handle_ang), math.sin(handle_ang)
    h_pts = [
        Vector((lx + hx_dir * 6.9,  ly + hy_dir * 6.9,  z0 + h_cup + 0.4)),
        Vector((lx + hx_dir * 11.5, ly + hy_dir * 11.5, z0 + h_cup + 0.2)),
        Vector((lx + hx_dir * 17.5, ly + hy_dir * 17.5, z0 + h_cup - 0.5)),
        Vector((lx + hx_dir * 23.0, ly + hy_dir * 23.0, z0 + h_cup - 1.5)),
        Vector((lx + hx_dir * 27.2, ly + hy_dir * 27.2, z0 + h_cup - 2.4)),
        Vector((lx + hx_dir * 29.5, ly + hy_dir * 29.5, z0 + h_cup - 2.8)),
    ]
    # Flat carved paddle cross-section (wide horizontal, thin vertical!)
    h_rads = [(1.45, 0.72), (1.18, 0.62), (1.08, 0.58), (1.28, 0.60), (1.52, 0.62), (0.85, 0.40)]
    h_s, h_r = catmull_rom_resample(h_pts, h_rads, 18)
    add_swept_tube(bm, h_s, h_r, n_seg=10, mat_idx=M_WOOD, uv_u_scale=0.85, uv_v_scale=1.6, smooth=False, vc_val=(0.56, 0.0, 0.92, 1.0))

    # Braided hemp hanging loop tied cleanly around the carved tail neck of the ladle handle!
    tail_p = h_pts[4]
    loop_pts = []
    for k in range(15):
        a = math.tau * k / 14.0
        # Small drooping cord loop hanging off the end of the handle
        off_fwd = (1.6 + 2.6 * (0.5 - 0.5 * math.cos(a))) * Vector((hx_dir, hy_dir, 0.0))
        off_side = 1.45 * math.sin(a) * Vector((-hy_dir, hx_dir, 0.0))
        off_z = -0.8 * (0.5 - 0.5 * math.cos(a)) * Vector((0.0, 0.0, 1.0))
        loop_pts.append(tail_p + off_fwd + off_side + off_z)
    add_swept_tube(bm, loop_pts, [0.34] * len(loop_pts), n_seg=8, mat_idx=M_ROPE, uv_u_scale=1.0, uv_v_scale=4.5, smooth=True, vc_val=(0.68, 0.0, 0.90, 1.0), cap_ends=False)

    # 1D) 2 Riveted Forged-Iron Barrel Hoops (TRUE hollow beveled wrought-iron straps + lapped seams + 10 domed rivets!)
    for z_band, r_in_b, r_out_b in ((z0 + 2.3, 6.52, 6.96), (z0 + 7.9, 7.38, 7.82)):
        n_h = 28
        hz = 0.68
        tmp_h = bmesh.new()
        v_ib, v_it, v_ob, v_ot = [], [], [], []
        for k in range(n_h):
            ang = math.tau * k / float(n_h)
            ca, sa = math.cos(ang), math.sin(ang)
            # Subtle hand-forged hammer waviness + slight lapped overlap bulge near k=0
            lap = 0.16 if k in (0, 1, n_h - 1) else 0.0
            v_ib.append(tmp_h.verts.new(ue_to_bl(lx + r_in_b * ca,              ly + r_in_b * sa,              z_band - hz)))
            v_it.append(tmp_h.verts.new(ue_to_bl(lx + r_in_b * ca,              ly + r_in_b * sa,              z_band + hz)))
            v_ob.append(tmp_h.verts.new(ue_to_bl(lx + (r_out_b + lap) * ca,     ly + (r_out_b + lap) * sa,     z_band - hz * 0.90)))
            v_ot.append(tmp_h.verts.new(ue_to_bl(lx + (r_out_b + lap) * ca,     ly + (r_out_b + lap) * sa,     z_band + hz * 0.90)))
        for k in range(n_h):
            kn = (k + 1) % n_h
            tmp_h.faces.new((v_ob[k], v_ob[kn], v_ot[kn], v_ot[k]))
            tmp_h.faces.new((v_ot[k], v_ot[kn], v_it[kn], v_it[k]))
            tmp_h.faces.new((v_it[k], v_it[kn], v_ib[kn], v_ib[k]))
            tmp_h.faces.new((v_ib[k], v_ib[kn], v_ob[kn], v_ob[k]))
        copy_tmp_to_bm(bm, tmp_h, M_IRON, smooth=False, uv_fn=lambda lp, f, ov: (lp.vert.co.x * 6.0, lp.vert.co.z * 6.0), vc_fn=lambda lp, f: (0.45, 0.0, 0.90, 1.0))

        # 5 domed hammered iron rivets per hoop
        for rv_i in range(5):
            ang = handle_ang + 0.12 + math.tau * rv_i / 5.0
            rx_p = lx + (r_out_b + 0.08) * math.cos(ang)
            ry_p = ly + (r_out_b + 0.08) * math.sin(ang)
            tmp_rv = bmesh.new()
            bmesh.ops.create_icosphere(tmp_rv, subdivisions=2, radius=0.0038)
            bmesh.ops.transform(tmp_rv, matrix=Matrix.Translation(ue_to_bl(rx_p, ry_p, z_band)), verts=tmp_rv.verts)
            copy_tmp_to_bm(bm, tmp_rv, M_IRON, smooth=True, vc_fn=lambda lp, f: (0.68, 0.0, 0.95, 1.0))

    # =========================================================================
    # 2) HAND-HEWN OAK MARKER STAKE + GROUNDED STONE COLLAR + HEMP LASHING + FORGED S-HOOK
    # =========================================================================
    # Seated solidly ON Tier 2 mossy travertine shelf (+18.5, +49.0) with deep -2 cm burial -> ZERO floating collar!
    px, py = 18.5, 49.0
    z_shelf = 21.0
    z_post_bot = -2.0
    post_h = 56.0  # protrudes cleanly 33.0 cm above Tier 2 shelf (top Z = 54.0 cm)
    lean_x, lean_y = 1.4, -1.2

    # 2A) Hand-hewn 8-sided weathered oak mine post with authentic flat-sawn chamfered crown (NOT sharp pencil tip!)
    tmp_p = bmesh.new()
    n_p_sides = 8
    n_p_z = 20
    p_rings = []
    p_uv = {}
    for iz in range(n_p_z):
        t = iz / float(n_p_z - 1)
        zz = z_post_bot + post_h * t
        cx_p = px + lean_x * t
        cy_p = py + lean_y * t
        base_r = 2.90 * (1.0 - 0.10 * t)
        rope_waist = 1.0 - 0.06 * math.exp(-((t - 0.74) / 0.05) ** 2)
        # Authentic flat-sawn bevel crown (only bevels top 6% gently by 24%, never a sharp cone!)
        crown_bevel = 1.0 - 0.24 * smoothstep(0.93, 1.0, t)
        rr = base_r * rope_waist * crown_bevel
        twist = 0.14 * math.sin(t * 2.5) + math.radians(14.0)
        rg = []
        for k in range(n_p_sides):
            ang = twist + math.tau * k / float(n_p_sides)
            adze = 1.0 + 0.055 * math.sin(t * 13.0 + k * 2.3) + 0.04 * math.cos(k * 3.0)
            v = tmp_p.verts.new(ue_to_bl(cx_p + rr * adze * math.cos(ang), cy_p + rr * adze * math.sin(ang), zz))
            p_uv[v] = (k / float(n_p_sides) * 2.1, t * 2.4)
            rg.append(v)
        p_rings.append(rg)
    for iz in range(n_p_z - 1):
        for k in range(n_p_sides):
            kn = (k + 1) % n_p_sides
            tmp_p.faces.new((p_rings[iz][k], p_rings[iz][kn], p_rings[iz + 1][kn], p_rings[iz + 1][k]))
    v_pb = tmp_p.verts.new(ue_to_bl(px, py, z_post_bot))
    # Flat slightly weathered top end-grain cap (0.3 cm gentle crown dome, NOT pointed spike!)
    v_pt = tmp_p.verts.new(ue_to_bl(px + lean_x, py + lean_y, z_post_bot + post_h + 0.35))
    p_uv[v_pb] = (0.5, 0.0)
    p_uv[v_pt] = (0.5, 2.45)
    for k in range(n_p_sides):
        kn = (k + 1) % n_p_sides
        tmp_p.faces.new((p_rings[0][kn], p_rings[0][k], v_pb))
        tmp_p.faces.new((p_rings[-1][k], p_rings[-1][kn], v_pt))

    def post_vc(lp, f):
        z_u = lp.vert.co.z * 100.0
        t_above = clamp((z_u - z_shelf) / 33.0, 0.0, 1.0)
        warm = 0.24 + 0.42 * smoothstep(0.08, 0.72, t_above)
        damp_moss = 0.58 * (1.0 - smoothstep(0.0, 0.32, t_above))
        return (warm, damp_moss, 0.92, 1.0)

    copy_tmp_to_bm(bm, tmp_p, M_WOOD, smooth=False, uv_fn=lambda lp, f, ov: p_uv.get(ov, (0.5, 0.5)), vc_fn=post_vc)

    # 2B) Grounded Stone-Wedged Karst Pebble Collar sunk cleanly into the Tier 2 mossy shelf (0 hover!)
    for w_i in range(6):
        ang = math.tau * w_i / 6.0 + 0.35
        wr = 3.8 + 0.6 * math.sin(w_i * 2.1)
        wx = px + lean_x * 0.40 + wr * math.cos(ang)
        wy = py + lean_y * 0.40 + wr * math.sin(ang)
        wz = z_shelf - 1.2 + 0.5 * math.cos(w_i * 1.9)
        tmp_w = bmesh.new()
        bmesh.ops.create_icosphere(tmp_w, subdivisions=2, radius=0.036)
        for v in tmp_w.verts:
            p_loc = Vector((v.co.x * 100.0, v.co.y * 100.0, v.co.z * 100.0))
            n_w = 1.0 + 0.22 * fbm3(p_loc * 3.0, float(w_i + 1))
            v.co = Vector((v.co.x * 1.25 * n_w, v.co.y * 0.95 * n_w, v.co.z * 0.72 * n_w))
        m_w = Matrix.Translation(ue_to_bl(wx, wy, wz)) @ Matrix.Rotation(ang + 0.4, 4, "Z")
        bmesh.ops.transform(tmp_w, matrix=m_w, verts=tmp_w.verts)
        copy_tmp_to_bm(bm, tmp_w, M_ROCK, smooth=True, vc_fn=lambda lp, f: (0.48, 0.52, 0.82, 1.0))

    # 2C) 5-Turn Braided Hemp Rope Lashing wrapped tightly around the stake neck + tucked hanging tail!
    z_rope0 = z_post_bot + post_h * 0.70
    rope_pts = []
    n_turns = 5
    steps_per_turn = 18
    for s in range(n_turns * steps_per_turn + 1):
        u = s / float(n_turns * steps_per_turn)
        ang = math.tau * n_turns * u + 0.6
        t_here = 0.70 + 0.10 * u
        cx_r = px + lean_x * t_here
        cy_r = py + lean_y * t_here
        rr_r = 2.80 + 0.08 * math.sin(ang * 4.0)
        zz_r = z_rope0 + 5.0 * u
        rope_pts.append(Vector((cx_r + rr_r * math.cos(ang), cy_r + rr_r * math.sin(ang), zz_r)))
    add_swept_tube(bm, rope_pts, [0.44] * len(rope_pts), n_seg=8, mat_idx=M_ROPE, uv_u_scale=1.0, uv_v_scale=5.2, smooth=True, vc_val=(0.55, 0.0, 0.88, 1.0))

    t_tail = 0.72
    ct_x, ct_y = px + lean_x * t_tail, py + lean_y * t_tail
    tail_pts = [
        Vector((ct_x + 2.8, ct_y + 1.4, z_rope0 + 1.6)),
        Vector((ct_x + 3.3, ct_y + 1.9, z_rope0 + 0.0)),
        Vector((ct_x + 3.1, ct_y + 2.1, z_rope0 - 3.2)),
        Vector((ct_x + 3.4, ct_y + 2.4, z_rope0 - 6.6)),
    ]
    add_swept_tube(bm, tail_pts, [0.46, 0.42, 0.38, 0.30], n_seg=8, mat_idx=M_ROPE, uv_u_scale=1.0, uv_v_scale=5.0, smooth=True, vc_val=(0.52, 0.0, 0.86, 1.0))

    # 2D) Bolted Forged-Iron Collar Strap + Articulated Scroll-Tip Blacksmith S-Hook!
    t_hk = 0.855
    cx_h = px + lean_x * t_hk
    cy_h = py + lean_y * t_hk
    z_hk = z_post_bot + post_h * t_hk

    # Forged iron collar band wrapping snugly around octagonal stake
    tmp_col = bmesh.new()
    n_c = 16
    hz_c = 1.05
    v_ib, v_it, v_ob, v_ot = [], [], [], []
    for k in range(n_c):
        a = math.tau * k / float(n_c)
        ca, sa = math.cos(a), math.sin(a)
        v_ib.append(tmp_col.verts.new(ue_to_bl(cx_h + 2.48 * ca, cy_h + 2.48 * sa, z_hk - hz_c)))
        v_it.append(tmp_col.verts.new(ue_to_bl(cx_h + 2.48 * ca, cy_h + 2.48 * sa, z_hk + hz_c)))
        v_ob.append(tmp_col.verts.new(ue_to_bl(cx_h + 3.05 * ca, cy_h + 3.05 * sa, z_hk - hz_c * 0.90)))
        v_ot.append(tmp_col.verts.new(ue_to_bl(cx_h + 3.05 * ca, cy_h + 3.05 * sa, z_hk + hz_c * 0.90)))
    for k in range(n_c):
        kn = (k + 1) % n_c
        tmp_col.faces.new((v_ob[k], v_ob[kn], v_ot[kn], v_ot[k]))
        tmp_col.faces.new((v_ot[k], v_ot[kn], v_it[kn], v_it[k]))
        tmp_col.faces.new((v_it[k], v_it[kn], v_ib[kn], v_ib[k]))
        tmp_col.faces.new((v_ib[k], v_ib[kn], v_ob[kn], v_ob[k]))
    copy_tmp_to_bm(bm, tmp_col, M_IRON, smooth=False, vc_fn=lambda lp, f: (0.42, 0.0, 0.88, 1.0))

    # 2 forged bolt heads clamping the iron collar
    for ba in (math.radians(-65.0), math.radians(115.0)):
        tmp_b = bmesh.new()
        bmesh.ops.create_icosphere(tmp_b, subdivisions=1, radius=0.0055)
        bmesh.ops.transform(tmp_b, matrix=Matrix.Translation(ue_to_bl(cx_h + 3.10 * math.cos(ba), cy_h + 3.10 * math.sin(ba), z_hk)), verts=tmp_b.verts)
        copy_tmp_to_bm(bm, tmp_b, M_IRON, smooth=False, vc_fn=lambda lp, f: (0.65, 0.0, 0.95, 1.0))

    # Horizontal forged iron mounting arm + closed forged eyelet ring + curved tapered scroll-tip S-hook!
    hk_dir = Vector((math.cos(math.radians(24.0)), math.sin(math.radians(24.0)), 0.0))
    arm_pts = [
        Vector((cx_h, cy_h, z_hk)) + hk_dir * 2.6,
        Vector((cx_h, cy_h, z_hk + 0.3)) + hk_dir * 5.4,
        Vector((cx_h, cy_h, z_hk + 0.1)) + hk_dir * 7.8,
        Vector((cx_h, cy_h, z_hk - 1.4)) + hk_dir * 9.2,
        Vector((cx_h, cy_h, z_hk - 4.4)) + hk_dir * 9.0,
        Vector((cx_h, cy_h, z_hk - 6.8)) + hk_dir * 7.2,
        Vector((cx_h, cy_h, z_hk - 6.9)) + hk_dir * 4.8,
        Vector((cx_h, cy_h, z_hk - 5.2)) + hk_dir * 3.7,
        Vector((cx_h, cy_h, z_hk - 4.0)) + hk_dir * 4.6,  # classic blacksmith coiled scroll finial!
    ]
    arm_rads = [0.62, 0.56, 0.52, 0.50, 0.48, 0.44, 0.38, 0.30, 0.20]
    a_s, a_r = catmull_rom_resample(arm_pts, [(r, r) for r in arm_rads], 28)
    add_swept_tube(bm, a_s, a_r, n_seg=10, mat_idx=M_IRON, smooth=True, vc_val=(0.56, 0.0, 0.92, 1.0))


def bake_bvh_hemisphere_ao(me: bpy.types.Mesh, n_rays: int = 16, max_dist_m: float = 0.65):
    """Bakes true offline Fibonacci hemisphere ambient occlusion directly into Vertex Color B (multiplicative)!
    Zero runtime GPU cost — adds museum-grade crevice depth inside stalactite flutes, stave grooves & rope coils!"""
    me.calc_loop_triangles()
    verts = [v.co.copy() for v in me.vertices]
    tris = [(t.vertices[0], t.vertices[1], t.vertices[2]) for t in me.loop_triangles]
    bvh = BVHTree.FromPolygons(verts, tris)

    # Precompute golden-angle cosine-weighted Fibonacci hemisphere unit vectors in local tangent space
    golden_ang = math.pi * (3.0 - math.sqrt(5.0))
    hemi_dirs = []
    for i in range(n_rays):
        z = (i + 0.5) / float(n_rays)
        r = math.sqrt(max(0.0, 1.0 - z * z))
        th = golden_ang * i
        hemi_dirs.append((r * math.cos(th), r * math.sin(th), z))

    vert_ao = [1.0] * len(me.vertices)
    for vi, v in enumerate(me.vertices):
        n = v.normal
        if n.length_squared < 1e-8:
            continue
        ref = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.90 else Vector((1.0, 0.0, 0.0))
        t1 = n.cross(ref).normalized()
        t2 = n.cross(t1).normalized()
        origin = v.co + n * 0.004  # 4 mm bias avoids self-hit
        occ = 0.0
        for dx, dy, dz in hemi_dirs:
            d = (t1 * dx + t2 * dy + n * dz).normalized()
            hit, _, _, dist = bvh.ray_cast(origin, d, max_dist_m)
            if hit is not None:
                # Distance-attenuated occlusion (tight crevices dark, distant walls gentle)
                occ += (1.0 - (dist / max_dist_m) * 0.65)
        ao = clamp(1.0 - (occ / float(n_rays)) * 0.78, 0.28, 1.0)
        vert_ao[vi] = ao

    col_attr = me.color_attributes.active_color
    if col_attr is not None:
        for poly in me.polygons:
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index
                c = col_attr.data[li].color
                # Preserve material-authored AO floor while baking crisp geometric BVH AO!
                col_attr.data[li].color = (c[0], c[1], clamp(c[2] * vert_ao[vi], 0.22, 1.0), 1.0)


def build_polar_water_mesh(out_fbx: Path) -> dict:
    """High-res concentric POLAR mineral spring water disc at Z=WATER_Z (24.0 cm) — 144x24 smooth oval."""
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.verify()

    n_th = 144
    n_rad = 24
    r_max = 0.985

    cx0, cy0 = polar_to_xy(0.0, 0.0)
    v_center = bm.verts.new(ue_to_bl(cx0, cy0, WATER_Z))

    rings = []
    for ir in range(1, n_rad + 1):
        r = r_max * (ir / float(n_rad))
        ring = []
        for ith in range(n_th):
            ang = math.tau * ith / float(n_th)
            px, py = polar_to_xy(r, ang)
            ring.append(bm.verts.new(ue_to_bl(px, py, WATER_Z)))
        rings.append(ring)

    def assign_water_uv(f):
        f.material_index = 0
        f.smooth = True
        for lp in f.loops:
            ux = lp.vert.co.x * 100.0
            uy = -lp.vert.co.y * 100.0
            lp[uv_lay].uv = (0.5 + (ux - HERO_DRIP_XY[0]) / 96.0, 0.5 + (uy - HERO_DRIP_XY[1]) / 96.0)

    for ith in range(n_th):
        inext = (ith + 1) % n_th
        f = bm.faces.new((v_center, rings[0][inext], rings[0][ith]))
        assign_water_uv(f)
    for ir in range(n_rad - 1):
        for ith in range(n_th):
            inext = (ith + 1) % n_th
            f = bm.faces.new((rings[ir][ith], rings[ir][inext], rings[ir + 1][inext], rings[ir + 1][ith]))
            assign_water_uv(f)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if sum(f.normal.z for f in bm.faces) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new("SM_DungeonEvent_KarstMineralSpring_Water")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials.new("M_CAV_KarstSpringWater"))
    me.update()
    me.calc_loop_triangles()

    w_verts = [Vector((v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0)) for v in me.vertices]
    w_tris  = [(t.vertices[0], t.vertices[1], t.vertices[2]) for t in me.loop_triangles]
    w_bvh = BVHTree.FromPolygons(w_verts, w_tris)
    covered, total, leaks = 0, 0, 0
    for r_t in (0.15, 0.35, 0.55, 0.72, 0.86, 1.04, 1.25):
        for ith in range(48):
            ang = math.tau * ith / 48.0
            px, py = polar_to_xy(r_t, ang)
            hit, _, _, _ = w_bvh.ray_cast(Vector((px, py, WATER_Z + 10.0)), Vector((0.0, 0.0, -1.0)), 25.0)
            if r_t <= 0.90:
                total += 1
                if hit is not None:
                    covered += 1
            else:
                if hit is not None:
                    leaks += 1

    obj = bpy.data.objects.new("SM_DungeonEvent_KarstMineralSpring_Water", me)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="X",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        use_tspace=True,
        bake_space_transform=False,
        path_mode="AUTO",
    )
    return {
        "fbx": str(out_fbx),
        "tris": len(me.loop_triangles),
        "water_z_cm": WATER_Z,
        "covered": covered,
        "total": total,
        "leaks": leaks,
    }


def main():
    t0 = time.time()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    bm = bmesh.new()
    build_polar_basin_bmesh(bm)
    add_sculpted_karst_flowstone_and_stalactites(bm)
    add_coopered_oak_ladle_and_marker_stake(bm)

    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.normal_update()

    me = bpy.data.meshes.new("SM_DungeonEvent_KarstMineralSpring")
    bm.to_mesh(me)
    bm.free()

    for mname in ("KarstSpringRock", "CooperedOak", "ForgedIron", "HempRope"):
        me.materials.append(bpy.data.materials.new(mname))
    me.update()

    # Bake 16-ray Fibonacci BVHTree hemisphere ambient occlusion into Vertex Color B!
    bake_bvh_hemisphere_ao(me, n_rays=16, max_dist_m=0.65)
    me.update()
    me.calc_loop_triangles()
    rock_tris = len(me.loop_triangles)

    xs = [v.co.x * 100.0 for v in me.vertices]
    ys = [-v.co.y * 100.0 for v in me.vertices]
    zs = [v.co.z * 100.0 for v in me.vertices]
    bmin = [round(min(xs), 2), round(min(ys), 2), round(min(zs), 2)]
    bmax = [round(max(xs), 2), round(max(ys), 2), round(max(zs), 2)]
    bsize = [round(bmax[i] - bmin[i], 2) for i in range(3)]

    # Multi-view exterior backface audit in native Blender space
    b_verts = [v.co.copy() for v in me.vertices]
    b_tris  = [(t.vertices[0], t.vertices[1], t.vertices[2]) for t in me.loop_triangles]
    bvh = BVHTree.FromPolygons(b_verts, b_tris)
    backfaces, hit_cnt = 0, 0
    for deg in range(0, 360, 20):
        rad = math.radians(deg)
        for rz in (0.12, 0.34, 0.68, 1.08):
            ro = Vector((2.6 * math.cos(rad), 2.6 * math.sin(rad), rz))
            rd = (Vector((0.0, 0.0, rz * 0.72)) - ro).normalized()
            hit, nrm, _, _ = bvh.ray_cast(ro, rd, 5.0)
            if hit is not None:
                hit_cnt += 1
                if nrm.dot(rd) > 0.02:
                    backfaces += 1

    obj = bpy.data.objects.new("SM_DungeonEvent_KarstMineralSpring", me)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    rock_fbx = OUT_DIR / "SM_DungeonEvent_KarstMineralSpring.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(rock_fbx),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="X",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        use_tspace=True,
        bake_space_transform=False,
        path_mode="AUTO",
        colors_type="LINEAR",
    )

    water_fbx = OUT_DIR / "SM_DungeonEvent_KarstMineralSpring_Water.fbx"
    water_info = build_polar_water_mesh(water_fbx)

    receipt = {
        "batch": "KarstMineralSpring_20261209_V4_DetailUpgrade",
        "elapsed_sec": round(time.time() - t0, 1),
        "rock_mesh": {
            "fbx": str(rock_fbx),
            "tris": rock_tris,
            "slots": ["KarstSpringRock", "CooperedOak", "ForgedIron", "HempRope"],
            "min_cm": bmin,
            "max_cm": bmax,
            "size_cm": bsize,
            "backfaces": backfaces,
            "ray_hits": hit_cnt,
            "bvh_ao_rays": 16,
        },
        "water_mesh": water_info,
        "anchors_cm": {
            "hero_drip_tip": [HERO_DRIP_XY[0], HERO_DRIP_XY[1], 69.5],
            "pool_impact": [HERO_DRIP_XY[0], HERO_DRIP_XY[1], WATER_Z],
            "beacon_glow": [10.0, -2.0, 118.0],
        },
    }
    (OUT_DIR / "karst_spring_blender_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"BLENDER_KARST_SPRING_V4_OK | rock_tris={rock_tris} size={bsize} backfaces={backfaces}/{hit_cnt} | water_tris={water_info['tris']} cov={water_info['covered']}/{water_info['total']} leaks={water_info['leaks']} | sec={receipt['elapsed_sec']}", flush=True)


if __name__ == "__main__":
    main()
