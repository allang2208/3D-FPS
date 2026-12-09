"""3A Multi-Island BVH Proximity AO, Storytelling Wear/Soot/Mud Baker & Zero-Overlap Helper for HunterLodge-R6.

Fixes the key weakness of single-island vertex curvature baking: in modular timber/stone/plank meshes,
adjacent planks, beams, posts, straps, and stone blocks are separate watertight islands with zero shared
concave edges. This baker casts real BVH hemisphere occlusion rays across ALL islands of the joined mesh,
producing rich physical crevice grime (R), ground/deck mud splash & moss (G), and hand/foot/edge wear (B),
plus explicit storytelling zones (hearth/smokehouse soot, foot-traffic floor paths, butcher oil/blood,
tannin stains, rain-drip darkening under eaves/sills, arrow-worn bullseye center).
"""
from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def _hash3(x: float, y: float, z: float) -> float:
    v = (
        math.sin(x * 7.3 + y * 5.1 + z * 6.7) * 0.42
        + math.cos(x * 13.7 - y * 11.3 + z * 9.2) * 0.33
        + math.sin(x * 23.1 + y * 19.7 - z * 17.5) * 0.25
    )
    return 0.5 + 0.5 * v


# 14 well-distributed hemisphere sample directions in tangent space (+Z = normal)
_HEMI_DIRS = [
    (0.000, 0.000, 1.000),
    (0.500, 0.000, 0.866),
    (-0.250, 0.433, 0.866),
    (-0.250, -0.433, 0.866),
    (0.766, 0.259, 0.588),
    (0.259, 0.766, 0.588),
    (-0.559, 0.559, 0.612),
    (-0.766, -0.259, 0.588),
    (-0.259, -0.766, 0.588),
    (0.559, -0.559, 0.612),
    (0.920, 0.000, 0.392),
    (0.000, 0.920, 0.392),
    (-0.920, 0.000, 0.392),
    (0.000, -0.920, 0.392),
]


def bake_rich_weathering(
    obj,
    ground_mud_cm: float = 55.0,
    is_wall_mounted: bool = False,
    ao_radius_m: float = 0.42,
    soot_zones: list[tuple[tuple[float, float, float], float, float]] | None = None,
    stain_zones: list[tuple[tuple[float, float, float], tuple[float, float, float], float]] | None = None,
    wear_zones: list[tuple[tuple[float, float, float], tuple[float, float, float], float]] | None = None,
    deck_mud_z_cm: float | None = None,
    eave_drip_z_cm: float | None = None,
):
    """Overwrite 'Col' vertex color attribute with rich BVH multi-island AO + storytelling weathering.

    Channels (read by M_HunterLodge_NormandyArch):
      R = crevice AO, plank-seam dirt, soot, oil/blood/tannin stains, rain-drip grime (0 clean .. 1 heavy grime)
      G = ground/deck mud splash, rising damp & moss/lichen growth (0 dry .. 1 mossy/muddy)
      B = convex edge rub, chipped corners, foot-traffic & hand-touch worn polish (0 matte .. 1 worn/scuffed)
    All zone coordinates are in UE centimetre space (X, Y, Z) -> automatically mapped to Blender metres (X/100, -Y/100, Z/100).
    """
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Build BVH tree in Blender local metres for true cross-island ambient occlusion!
    bvh = BVHTree.FromBMesh(bm)

    zs = [vv.co.z for vv in bm.verts]
    z_min = min(zs) if zs else 0.0
    z_max = max(zs) if zs else 1.0
    z_span = max(0.05, z_max - z_min)

    # Pre-convert storytelling zones into Blender metres
    soot_m = [
        (Vector((c[0] / 100.0, -c[1] / 100.0, c[2] / 100.0)), r / 100.0, strength)
        for c, r, strength in (soot_zones or [])
    ]
    stain_m = [
        (
            Vector((c[0] / 100.0, -c[1] / 100.0, c[2] / 100.0)),
            Vector((max(0.02, rad[0] / 100.0), max(0.02, rad[1] / 100.0), max(0.02, rad[2] / 100.0))),
            strength,
        )
        for c, rad, strength in (stain_zones or [])
    ]
    wear_m = [
        (
            Vector((c[0] / 100.0, -c[1] / 100.0, c[2] / 100.0)),
            Vector((max(0.02, rad[0] / 100.0), max(0.02, rad[1] / 100.0), max(0.02, rad[2] / 100.0))),
            strength,
        )
        for c, rad, strength in (wear_zones or [])
    ]

    v_rgb = {}
    for vv in bm.verts:
        co = vv.co
        n_v = vv.normal
        if n_v.length < 1e-6:
            n_v = Vector((0.0, 0.0, 1.0))
        else:
            n_v = n_v.normalized()

        # 1. Local edge convexity / concavity
        convex_sum = 0.0
        concave_sum = 0.0
        n_edges = 0
        for e in vv.link_edges:
            if len(e.link_faces) == 2:
                f0, f1 = e.link_faces[0], e.link_faces[1]
                ang = e.calc_face_angle(0.0)
                if ang > 0.10:
                    d = (f1.calc_center_median() - f0.calc_center_median()).dot(f0.normal)
                    na = min(1.0, ang / 1.57)
                    if d < 0.0:
                        convex_sum += na
                    else:
                        concave_sum += na
                    n_edges += 1

        # 2. TRUE Multi-Island BVH Hemisphere AO (catches plank seams, corners, post joints, beam pockets!)
        ref_up = Vector((0.0, 0.0, 1.0)) if abs(n_v.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        t_ax = n_v.cross(ref_up).normalized()
        b_ax = n_v.cross(t_ax).normalized()
        orig = co + n_v * 0.008  # 8mm bias to clear own triangle cleanly
        occ_sum = 0.0
        for dx, dy, dz in _HEMI_DIRS:
            rdir = (t_ax * dx + b_ax * dy + n_v * dz).normalized()
            hit_loc, _hit_n, _hit_i, hit_d = bvh.ray_cast(orig, rdir, ao_radius_m)
            if hit_loc is not None:
                occ_sum += (1.0 - (hit_d / ao_radius_m)) ** 0.72
        bvh_ao = min(1.0, occ_sum / (len(_HEMI_DIRS) * 0.42))

        # Multi-frequency organic patina noise
        n_macro = _hash3(co.x * 1.15, co.y * 1.15, co.z * 1.15)
        n_med = _hash3(co.x * 3.1 + 1.7, co.y * 3.1 - 0.9, co.z * 3.1 + 2.3)
        n_streak = _hash3(co.x * 4.8 + 0.5, co.y * 4.8 - 1.2, co.z * 0.85)  # vertical rain streaks!

        # R channel: Crevice AO + underside shadow + rain streaks + organic dirt + storytelling soot/stains
        cav = min(1.0, concave_sum / max(1.0, n_edges * 0.55))
        underside = max(0.0, -n_v.z) * 0.48
        r_grime = (
            bvh_ao * 0.72
            + cav * 0.55
            + underside
            + 0.14 * (n_macro - 0.25)
            + 0.14 * n_streak * (1.0 - abs(n_v.z))
        )
        # Rain-drip darkening band right under cabin/shed eaves
        z_cm = co.z * 100.0
        if eave_drip_z_cm is not None:
            dz_eave = eave_drip_z_cm - z_cm
            if -6.0 <= dz_eave <= 68.0:
                drip_f = max(0.0, 1.0 - max(0.0, dz_eave) / 68.0)
                r_grime += 0.36 * drip_f * (0.55 + 0.55 * n_streak)

        for sc, sr, sstr in soot_m:
            dist = (co - sc).length
            if dist < sr:
                fall = (1.0 - dist / sr) ** 1.25
                r_grime += sstr * fall * (0.72 + 0.36 * n_med)
        for st_c, st_r, st_str in stain_m:
            dv = co - st_c
            nd = math.sqrt((dv.x / st_r.x) ** 2 + (dv.y / st_r.y) ** 2 + (dv.z / st_r.z) ** 2)
            if nd < 1.0:
                r_grime += st_str * ((1.0 - nd) ** 1.1) * (0.70 + 0.40 * n_med)
        r_grime = min(1.0, max(0.0, r_grime))

        # G channel: Ground & raised-deck mud splash + mossy dampness on upward-facing outdoor wood/stone
        if is_wall_mounted:
            g_mud = min(1.0, max(0.0, 0.14 * n_macro * (1.0 - (co.z - z_min) / z_span)))
        else:
            h_frac = max(0.0, 1.0 - (z_cm - 3.0) / max(12.0, ground_mud_cm))
            g_mud = (h_frac ** 1.25) * (0.72 + 0.48 * n_macro)
            # Also splash damp dirt/mud near raised porch/pallet deck surface!
            if deck_mud_z_cm is not None:
                dz_d = z_cm - deck_mud_z_cm
                if -4.0 <= dz_d <= 44.0:
                    df = max(0.0, 1.0 - max(0.0, dz_d) / 44.0)
                    g_mud = max(g_mud, (df ** 1.35) * (0.55 + 0.45 * n_streak))
            # Subtle woodland moss/lichen on weathered upward-facing exterior ledges/roof/stones
            up_moss = max(0.0, n_v.z - 0.35) / 0.65
            g_mud = max(g_mud, up_moss * 0.42 * max(0.0, n_macro - 0.30) / 0.70)
            g_mud = min(1.0, max(0.0, g_mud))

        # B channel: Convex worn edges, rubbed corners, foot-traffic & hand-touch sheen
        conv = min(1.0, convex_sum / max(1.0, n_edges * 0.50))
        top_rub = max(0.0, n_v.z) * 0.30 * (0.5 + 0.5 * n_med)
        b_wear = conv * 0.85 + top_rub + 0.18 * (n_med - 0.35)
        for wc, wr, wstr in wear_m:
            dv = co - wc
            nd = math.sqrt((dv.x / wr.x) ** 2 + (dv.y / wr.y) ** 2 + (dv.z / wr.z) ** 2)
            if nd < 1.0:
                wfall = (1.0 - nd) ** 1.15
                b_wear += wstr * wfall * (0.75 + 0.35 * n_med)
                # Worn foot-traffic / hand-rub zones also carry dark oiled-dirt polish in R!
                r_grime = min(1.0, r_grime + 0.28 * wstr * wfall)
        b_wear = min(1.0, max(0.0, b_wear))

        v_rgb[vv.index] = (r_grime, g_mud, b_wear, 1.0)

    bm.free()

    for attr in list(mesh.color_attributes):
        mesh.color_attributes.remove(attr)
    col_attr = mesh.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
    mesh.color_attributes.active_color = col_attr
    mesh.color_attributes.render_color_index = 0
    loops = mesh.loops
    for i, lp in enumerate(loops):
        col_attr.data[i].color = v_rgb[lp.vertex_index]


def finish_with_rich_weathering(builder, out_dir, lod_ratios=(1.0, 0.55, 0.28), **weather_kwargs) -> dict:
    """Drop-in wrapper around pg.AssetBuilder.finish() that replaces flat single-island VCol with BVH AO + stains!"""
    import props_geom as pg

    orig_fn = pg.bake_weathering_vcol

    def _custom_bake(obj, ground_mud_height_cm=46.0, is_wall_mounted=False):
        kw = dict(weather_kwargs)
        kw.setdefault("ground_mud_cm", ground_mud_height_cm)
        kw.setdefault("is_wall_mounted", is_wall_mounted)
        bake_rich_weathering(obj, **kw)

    pg.bake_weathering_vcol = _custom_bake
    try:
        return builder.finish(out_dir, lod_ratios=lod_ratios)
    finally:
        pg.bake_weathering_vcol = orig_fn
