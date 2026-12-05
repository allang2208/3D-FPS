"""Blender 5.1 High-Detail Sculptor Helpers for Scene 1 (Quarry Cavern Entrance Camp Polish):
  - 4 Karst Stalactite Kits (HeroPillar, CurtainCluster, MediumCluster, DripSpike)
    with fluted calcite ribs, travertine ring swells, flared ceiling-embed bosses & wet-tip VCol
  - Photorealistic Campfire Hearth Base (12 cleaved karst stones + scorched ash/ember core + charred oak pyre)
  - Upgraded Expedition Field Cot & Bedding (tufted mattress, draped folded wool blanket, pinched pillow)
  - Upgraded Firewood Rack + Oak Chopping Block
  - Causeway Shoreline Guide/Mooring Post with tarred rope collar & iron ring
"""
import math
import random
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, Matrix


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _clamp(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else (hi if x > hi else x)


def _smoothstep(e0: float, e1: float, x: float) -> float:
    if e1 == e0:
        return 1.0 if x >= e1 else 0.0
    t = _clamp((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def ue_to_bl(v) -> Vector:
    return Vector((v[0] * 0.01, -v[1] * 0.01, v[2] * 0.01))


def _export_bm(
    name: str, bm: bmesh.types.BMesh, mat_names, fbx_path: Path,
    uv_scale_m: float = 1.0, vcol_fn=None,
):
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                u, v = co.x / uv_scale_m, co.y / uv_scale_m
            elif ax >= ay:
                u, v = co.y / uv_scale_m, co.z / uv_scale_m
            else:
                u, v = co.x / uv_scale_m, co.z / uv_scale_m
            lp[uv_layer].uv = (u, v)
            if vcol_fn is not None:
                lp[col_layer] = vcol_fn(co, n, f.material_index)
            else:
                z_cm = co.z * 100.0
                mud = 1.0 - _smoothstep(0.0, 50.0, z_cm)
                ao = _clamp(0.45 + 0.55 * _smoothstep(-10.0, 90.0, z_cm), 0.25, 1.0)
                lp[col_layer] = (mud, ao, 0.5, 1.0)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    bm.to_mesh(me)
    bm.free()

    for mname in mat_names:
        mat = bpy.data.materials.new(mname)
        me.materials.append(mat)
    me.update()

    me.calc_loop_triangles()
    ue_verts = [Vector((v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0)) for v in me.vertices]
    ue_tris = [(t.vertices[0], t.vertices[2], t.vertices[1]) for t in me.loop_triangles]
    mn = [round(min(v[i] for v in ue_verts), 2) for i in range(3)]
    mx = [round(max(v[i] for v in ue_verts), 2) for i in range(3)]
    sz = [round(mx[i] - mn[i], 2) for i in range(3)]

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="SRGB",
    )
    print(f"[KIT-R8] {name} -> {fbx_path.name} | size_cm={sz} min={mn} max={mx} tris={len(ue_tris)}")
    return {
        "name": name, "fbx": str(fbx_path), "min_cm": mn, "max_cm": mx, "size_cm": sz,
        "tris": len(ue_tris), "mat_slots": list(mat_names),
    }, (ue_verts, ue_tris)


def _add_fluted_spear(
    bm: bmesh.types.BMesh,
    root_xy, top_embed_cm: float, drop_len_cm: float,
    r_root_cm: float, r_tip_cm: float,
    rng: random.Random, segs: int = 12, n_rings: int = 16,
    flute_n: int = 5, flute_amp: float = 0.16, mat_idx: int = 0,
):
    """Adds one organic fluted calcite stalactite spear hanging from +top_embed_cm down to -drop_len_cm."""
    rx, ry = root_xy
    ph1 = rng.uniform(0.0, 6.283)
    ph2 = rng.uniform(0.0, 6.283)
    ph3 = rng.uniform(0.0, 6.283)
    # Slight organic karst drift along drop
    drift_x = rng.uniform(-0.045, 0.045) * drop_len_cm
    drift_y = rng.uniform(-0.045, 0.045) * drop_len_cm
    bulge_freq = rng.uniform(2.2, 4.2)

    rings = []
    for ri in range(n_rings + 1):
        t = ri / n_rings  # 0 at top ceiling root (+top_embed), 1 at hanging tip (-drop_len)
        z = _lerp(top_embed_cm, -drop_len_cm, t)
        # Keep embedded upper trunk (+10..+top_embed_cm) slightly tapered inward inside solid VDB rock
        # so ZERO wide flat top cap can ever peek below curved cave ceilings!
        if z > 8.0:
            up_frac = _smoothstep(8.0, top_embed_cm, z)
            flare = _lerp(1.22, 0.85, up_frac)
        else:
            flare = 1.0 + 0.24 * (1.0 - _smoothstep(8.0, -35.0, z))
        t_vis = _smoothstep(18.0, -drop_len_cm, z)
        taper = (1.0 - t_vis) ** 1.15
        # Travertine drip-collar swells along the visible hanging body
        swell = 1.0 + 0.14 * math.sin(t_vis * math.pi * bulge_freq + ph3) * math.sin(t_vis * math.pi)
        r_base = max(r_tip_cm, r_root_cm * taper * flare * swell)
        if ri == n_rings:
            r_base = r_tip_cm

        cx = rx + drift_x * (t ** 1.35) + math.sin(t * 7.0 + ph1) * (r_root_cm * 0.08 * math.sin(t * math.pi))
        cy = ry + drift_y * (t ** 1.35) + math.cos(t * 6.5 + ph2) * (r_root_cm * 0.08 * math.sin(t * math.pi))

        ring = []
        for si in range(segs):
            ang = 2.0 * math.pi * si / segs
            # Multi-harmonic vertical calcite fluting (slightly twisted by height)
            a_tw = ang + 0.28 * t
            flute = (
                1.0
                + flute_amp * math.cos(flute_n * a_tw + ph1)
                + (flute_amp * 0.55) * math.sin((flute_n + 2) * a_tw + ph2)
                + 0.06 * math.cos(3.0 * ang - t * 9.0 + ph3)
            )
            r_cur = r_base * flute
            pt = ue_to_bl((cx + r_cur * math.cos(ang), cy + r_cur * math.sin(ang), z))
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    for ri in range(n_rings):
        rA, rB = rings[ri], rings[ri + 1]
        for si in range(segs):
            sn = (si + 1) % segs
            # Downward ring progression -> keep outward normals clean (recalc_face_normals also validates)
            f = bm.faces.new((rA[si], rB[si], rB[sn], rA[sn]))
            f.material_index = mat_idx
            f.smooth = True

    # Cap top root and faceted tip point
    f_top = bm.faces.new(tuple(rings[0]))
    f_top.material_index = mat_idx
    tip_pt = ue_to_bl((rx + drift_x, ry + drift_y, -drop_len_cm - rng.uniform(2.5, 6.0)))
    v_tip = bm.verts.new(tip_pt)
    last_r = rings[-1]
    for si in range(segs):
        sn = (si + 1) % segs
        ft = bm.faces.new((last_r[si], v_tip, last_r[sn]))
        ft.material_index = mat_idx
        ft.smooth = True


def _add_cleaved_rock(
    bm: bmesh.types.BMesh, center_ue, radii_ue, rng: random.Random,
    subdiv: int = 2, n_cuts: int = 5, mat_idx: int = 0, flat_bottom_z=None,
):
    """Creates a realistic multi-faceted cleaved limestone boulder/hearth stone."""
    ret = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    verts = ret["verts"]
    # Random angular cleavage planes carving crisp natural limestone facets
    planes = []
    for _ in range(n_cuts):
        nv = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.8, 1.0))).normalized()
        dist = rng.uniform(0.62, 0.88)
        planes.append((nv, dist))
    ph = (rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28))

    rx, ry, rz = radii_ue
    cx, cy, cz = center_ue
    for v in verts:
        p = v.co.copy()
        # Apply soft planar cleavage cuts
        for nv, dist in planes:
            d = p.dot(nv)
            if d > dist:
                p -= nv * ((d - dist) * 0.82)
        # Micro rock bump
        b = 1.0 + 0.08 * math.sin(p.x * 4.7 + ph[0]) * math.cos(p.y * 5.3 + ph[1]) + 0.05 * math.sin(p.z * 6.1 + ph[2])
        ux = cx + p.x * rx * b
        uy = cy + p.y * ry * b
        uz = cz + p.z * rz * b
        if flat_bottom_z is not None and uz < flat_bottom_z:
            uz = flat_bottom_z
        v.co = ue_to_bl((ux, uy, uz))

    vset = set(verts)
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx
            f.smooth = False


def sculpt_stalactite_kit(name: str, fbx_path: Path, style: str, seed: int):
    """Sculpts one of 4 karst stalactite clusters (Pivot Z=0 at ceiling plane; extends UP to +85..115 cm so curved VDB ceilings swallow 100% of roots!)."""
    rng = random.Random(seed)
    bm = bmesh.new()

    if style == "hero_pillar":
        _add_fluted_spear(bm, (0.0, 0.0), 115.0, 315.0, 44.0, 2.4, rng, segs=14, n_rings=20, flute_n=6, flute_amp=0.18)
        companions = [
            ( 42.0,  18.0, 110.0, 222.0, 26.0, 1.8),
            (-40.0,  24.0, 110.0, 192.0, 23.0, 1.6),
            ( 14.0, -44.0, 108.0, 238.0, 27.0, 1.8),
            (-34.0, -32.0, 105.0, 146.0, 19.0, 1.4),
            ( 62.0, -22.0, 102.0, 130.0, 17.0, 1.2),
            (-58.0,  -6.0, 102.0, 116.0, 16.0, 1.2),
        ]
        for cx, cy, te, dl, rr, rt in companions:
            _add_fluted_spear(bm, (cx, cy), te, dl, rr, rt, rng, segs=10, n_rings=16, flute_n=5, flute_amp=0.16)
        max_drop = 320.0
    elif style == "curtain":
        xs = [-92.0, -60.0, -30.0, 0.0, 32.0, 64.0, 94.0]
        lens = [120.0, 176.0, 208.0, 164.0, 198.0, 144.0, 104.0]
        rads = [ 19.0,  25.0,  28.0,  22.0,  26.0,  20.0,  17.0]
        for x, dl, rr in zip(xs, lens, rads):
            y = rng.uniform(-14.0, 14.0)
            _add_fluted_spear(bm, (x, y), 108.0, dl + rng.uniform(-10, 10), rr, 1.4, rng, segs=10, n_rings=16, flute_n=5, flute_amp=0.17)
        max_drop = 220.0
    elif style == "medium":
        specs = [
            (  0.0,   0.0, 98.0, 156.0, 25.0, 1.5),
            ( 30.0,  16.0, 96.0, 118.0, 18.0, 1.3),
            (-26.0,  20.0, 96.0, 102.0, 16.0, 1.2),
            ( 10.0, -30.0, 94.0, 130.0, 19.0, 1.3),
            (-28.0, -22.0, 94.0,  84.0, 14.0, 1.1),
        ]
        for cx, cy, te, dl, rr, rt in specs:
            _add_fluted_spear(bm, (cx, cy), te, dl, rr, rt, rng, segs=10, n_rings=15, flute_n=5, flute_amp=0.16)
        max_drop = 160.0
    else:  # drip_spike
        specs = [
            (  0.0,   0.0, 84.0, 92.0, 15.0, 1.1),
            ( 18.0,  11.0, 82.0, 66.0, 11.5, 1.0),
            (-16.0, -13.0, 82.0, 54.0, 10.0, 0.9),
        ]
        for cx, cy, te, dl, rr, rt in specs:
            _add_fluted_spear(bm, (cx, cy), te, dl, rr, rt, rng, segs=9, n_rings=13, flute_n=4, flute_amp=0.15)
        max_drop = 96.0

    def stal_vcol(co, n, midx):
        # Exact M_CAV_VDB_TriplanarKarst vertex color channel encoding:
        #   R = capillary dampness (0.06 at root -> 0.24 subtle wet calcite sheen at lower tips!)
        #   G = crevice AO multiplier (0.76 in flutes -> 0.96 on ridges -> 100% matched to VDB ceiling brightness!)
        #   B = convex limestone ridge highlight (0.45..0.85)
        #   A = 0.00 (Room 1 White-Cliff Karst biome -> 100% seamless match to VDB ceiling!)
        z_cm = co.z * 100.0
        tip_t = _smoothstep(20.0, -max_drop * 0.85, z_cm)
        damp = 0.06 + 0.18 * tip_t
        crevice = _clamp(0.76 + 0.20 * abs(n.x * 0.5 + n.y * 0.5), 0.74, 0.96)
        convex = _clamp(0.46 + 0.38 * tip_t, 0.45, 0.85)
        return (damp, crevice, convex, 0.0)

    return _export_bm(name, bm, ["MI_CAV_R8_KarstStalactite"], fbx_path, uv_scale_m=1.2, vcol_fn=stal_vcol)


def sculpt_campfire_hearth_base(name: str, fbx_path: Path, add_cylinder_fn):
    """Sculpts a photorealistic cleaved-karst stone ring, scorched ash/ember core & charred oak fire pyre!"""
    rng = random.Random(202612021)
    bm = bmesh.new()

    # 1) 12 irregular cleaved karst hearth stones forming an organic ring (r=45..53 cm, buried -12 cm -> 0 float!)
    n_stones = 12
    for i in range(n_stones):
        ang = (2.0 * math.pi * i / n_stones) + rng.uniform(-0.12, 0.12)
        rad = rng.uniform(44.5, 51.5)
        sx = rad * math.cos(ang)
        sy = rad * math.sin(ang)
        w = rng.uniform(12.5, 16.5)
        d = rng.uniform(10.5, 14.0)
        h = rng.uniform(11.0, 15.8)
        # Rotate each stone tangent to ring by swapping radii subtly via aspect
        rx = w * abs(math.sin(ang)) + d * abs(math.cos(ang))
        ry = d * abs(math.sin(ang)) + w * abs(math.cos(ang))
        _add_cleaved_rock(
            bm, (sx, sy, h * 0.42 - 3.5), (rx, ry, h * 0.72), rng,
            subdiv=2, n_cuts=6, mat_idx=0, flat_bottom_z=-12.0,
        )
    # 5 smaller outer wedge/chink stones nestled around ring perimeter
    for i in range(5):
        ang = rng.uniform(0.0, 6.283)
        rad = rng.uniform(55.0, 62.0)
        _add_cleaved_rock(
            bm, (rad * math.cos(ang), rad * math.sin(ang), 2.5),
            (rng.uniform(7.0, 10.5), rng.uniform(6.5, 9.5), rng.uniform(5.5, 8.0)),
            rng, subdiv=1, n_cuts=4, mat_idx=0, flat_bottom_z=-10.0,
        )

    # 2) Central scorched charcoal & glowing ember pit mound (r=48 cm, dome Z=-6..+8.5 cm)
    n_rad, n_ang = 7, 20
    ctr_v = bm.verts.new(ue_to_bl((0.0, 0.0, 8.2)))
    ash_rings = []
    for ri in range(1, n_rad + 1):
        tr = ri / n_rad
        r_cm = tr * 49.0
        ring = []
        for ai in range(n_ang):
            ang = 2.0 * math.pi * ai / n_ang
            bump = 1.6 * math.sin(ang * 5.0 + tr * 9.0) * (1.0 - 0.5 * tr) + 0.9 * math.cos(ang * 8.0 - tr * 11.0)
            z_cm = _lerp(8.0, -4.5, tr ** 1.35) + bump
            ring.append(bm.verts.new(ue_to_bl((r_cm * math.cos(ang), r_cm * math.sin(ang), z_cm))))
        ash_rings.append(ring)
    for ai in range(n_ang):
        an = (ai + 1) % n_ang
        f = bm.faces.new((ctr_v, ash_rings[0][an], ash_rings[0][ai]))
        f.material_index = 1
        f.smooth = True
    for ri in range(n_rad - 1):
        rA, rB = ash_rings[ri], ash_rings[ri + 1]
        for ai in range(n_ang):
            an = (ai + 1) % n_ang
            f = bm.faces.new((rA[ai], rA[an], rB[an], rB[ai]))
            f.material_index = 1
            f.smooth = True

    # 3) 6 charred criss-crossed split oak logs piled inside the stone ring
    log_specs = [
        ((-28.0, -14.0,  3.0), ( 16.0,  18.0, 23.0), 5.8, 4.6),
        (( 26.0, -18.0,  3.5), (-14.0,  16.0, 24.5), 5.6, 4.4),
        ((-12.0,  28.0,  3.2), ( 14.0, -14.0, 21.5), 5.4, 4.5),
        (( 18.0,  24.0,  3.0), (-20.0, -12.0, 19.5), 5.0, 4.2),
        ((-32.0,   4.0,  4.0), ( 22.0,  -6.0, 12.0), 4.6, 4.0),
        ((  6.0, -30.0,  3.5), ( -6.0,  22.0, 13.5), 4.4, 3.8),
    ]
    for p0, p1, r0, r1 in log_specs:
        add_cylinder_fn(bm, p0, p1, r0, r1, segs=9, mat_idx=2, bend_cm=rng.uniform(-1.4, 1.4))

    # 4) Forged-iron cauldron bail handle & vertical suspension hook connecting cauldron rim (Z=48) to spit bar (Z=69)!
    #    Eliminates any floating-cauldron look by physically suspending the pot from the roasting rack crossbar!
    for sx in (-17.5, 17.5):
        # Curved iron bail ear rods rising to central suspension hook directly around spit bar
        add_cylinder_fn(bm, (sx, 0.0, 46.0), (sx * 0.55, 0.0, 58.0), 1.05, 1.05, segs=7, mat_idx=3)
        add_cylinder_fn(bm, (sx * 0.55, 0.0, 58.0), (0.0, 0.0, 62.5), 1.05, 1.05, segs=7, mat_idx=3)
    # Central iron S-hook wrapping cleanly around the horizontal roasting spit bar at Z=67..71 cm
    add_cylinder_fn(bm, (0.0, 0.0, 62.0), (0.0, 0.0, 71.5), 1.2, 1.2, segs=8, mat_idx=3)
    add_cylinder_fn(bm, (-2.8, -2.5, 69.5), (2.8, 2.5, 69.5), 1.15, 1.15, segs=7, mat_idx=3)

    def hearth_vcol(co, n, midx):
        r_cm = math.hypot(co.x * 100.0, co.y * 100.0)
        z_cm = co.z * 100.0
        if midx == 1:
            # Ash/Ember pit: R = hot glowing ember core (strictly r < 24 cm!), G = soot AO
            ember = 1.0 - _smoothstep(8.0, 27.0, r_cm)
            ao = _clamp(0.35 + 0.65 * _smoothstep(-4.0, 8.0, z_cm), 0.2, 1.0)
            return (ember, ao, 0.5, 1.0)
        # Stones & logs: R = soot/char darkening near fire core (r < 42 cm), G = vertical AO
        soot = 1.0 - _smoothstep(24.0, 52.0, r_cm)
        ao = _clamp(0.45 + 0.55 * _smoothstep(-6.0, 22.0, z_cm), 0.25, 1.0)
        return (soot, ao, 0.5, 1.0)

    mat_names = ["MI_CAV_R8_CampRubbleRock", "M_CAV_R8_CampfireAshEmbers", "M_CAV_R10_MineWeatheredOak", "M_CAV_R8_TentIron"]
    return _export_bm(name, bm, mat_names, fbx_path, uv_scale_m=0.85, vcol_fn=hearth_vcol)


def sculpt_causeway_post(name: str, fbx_path: Path, add_cylinder_fn):
    """Sculpts a rugged weathered oak causeway guide/mooring post with wrapped tarred hemp rope collar & iron ring."""
    bm = bmesh.new()
    # Main stout slightly crooked debarked oak post (deeply buried -38 cm, rises to +82 cm)
    add_cylinder_fn(bm, (0.0, 0.0, -38.0), (2.2, -1.5, 82.0), 8.2, 6.4, segs=12, mat_idx=0, bend_cm=1.8)
    # 3 wrapped tarred rope collar turns around upper neck (Z=56..64 cm)
    for zi in range(3):
        zc = 56.5 + zi * 3.1
        pts = []
        segs = 14
        for si in range(segs):
            ang = 2.0 * math.pi * si / segs
            r = 7.6 + 0.3 * math.sin(ang * 3.0 + zi)
            pts.append((1.6 + r * math.cos(ang), -1.0 + r * math.sin(ang), zc + 0.5 * math.sin(ang + zi)))
        for si in range(segs):
            add_cylinder_fn(bm, pts[si], pts[(si + 1) % segs], 1.45, 1.45, segs=6, mat_idx=1, cap_ends=False)
    # Forged iron mooring collar & loop on side
    ring_pts = []
    for si in range(10):
        ang = 2.0 * math.pi * si / 10
        ring_pts.append((8.8 + 4.2 * math.cos(ang), -1.0, 48.0 + 4.2 * math.sin(ang)))
    for si in range(10):
        add_cylinder_fn(bm, ring_pts[si], ring_pts[(si + 1) % 10], 0.9, 0.9, segs=6, mat_idx=2, cap_ends=False)

    mat_names = ["M_CAV_R10_MineWeatheredOak", "MI_CAV_Quixel_Rope", "M_CAV_R8_TentIron"]
    return _export_bm(name, bm, mat_names, fbx_path, uv_scale_m=0.80)


def sculpt_camp_bedroll_v2(name: str, fbx_path: Path, add_cylinder_fn, add_thick_cloth_fn):
    """Upgraded rugged expedition field cot: mortised oak frame, X-braced legs, quilted tufted mattress,
    thick draped dark wool blanket with natural asymmetric folds & soft pinched pillow (ZERO cylinder tube!)."""
    bm = bmesh.new()
    # 1) Heavy oak frame rails, 6 sturdy legs & diagonal leg X-braces (Z=-3..31 cm)
    for sy in (-42.0, 42.0):
        add_cylinder_fn(bm, (-101.0, sy, 28.0), (101.0, sy, 28.0), 3.3, 3.3, segs=10, mat_idx=1)
        for sx in (-86.0, 0.0, 86.0):
            add_cylinder_fn(bm, (sx, sy, -3.0), (sx, sy, 31.5), 3.1, 2.8, segs=9, mat_idx=1)
    for sx in (-86.0, 0.0, 86.0):
        add_cylinder_fn(bm, (sx, -42.0, 24.0), (sx, 42.0, 24.0), 2.7, 2.7, segs=8, mat_idx=1)
        # Diagonal under-frame X-braces for realistic field-cot joinery
        add_cylinder_fn(bm, (sx, -40.0, 5.0), (sx, 40.0, 24.0), 2.0, 2.0, segs=7, mat_idx=1)
        add_cylinder_fn(bm, (sx,  40.0, 5.0), (sx, -40.0, 24.0), 2.0, 2.0, segs=7, mat_idx=1)
    # Rope lashing ties along side rails
    for sx in (-74.0, -44.0, -14.0, 14.0, 44.0, 74.0):
        for sy in (-42.0, 42.0):
            add_cylinder_fn(bm, (sx, sy - 3.6, 28.0), (sx, sy + 3.6, 28.0), 1.0, 1.0, segs=6, mat_idx=3)

    def mattress_mid_z(x, y):
        tu = _clamp((x + 94.0) / 188.0, 0.0, 1.0)
        tv = _clamp((y + 40.0) / 80.0, 0.0, 1.0)
        edge = math.sin(tu * math.pi) * math.sin(tv * math.pi)
        # Quilted diamond-tufted loft feel
        tuft = 1.15 * abs(math.sin(tu * math.pi * 6.0) * math.sin(tv * math.pi * 3.0))
        return 29.8 + 6.8 * (edge ** 0.42) + tuft

    # 2) Quilted linen mattress pad
    nu, nv = 18, 12
    grid_m = []
    for iu in range(nu):
        x = _lerp(-94.0, 94.0, iu / (nu - 1))
        grid_m.append([(x, _lerp(-40.0, 40.0, iv / (nv - 1)), mattress_mid_z(x, _lerp(-40.0, 40.0, iv / (nv - 1)))) for iv in range(nv)])
    add_thick_cloth_fn(bm, grid_m, thick_cm=4.8, mat_idx=0)

    # 3) Thick draped dark expedition wool blanket with casual turned-back fold & asymmetric side overhang!
    grid_b = []
    for iu in range(16):
        tu = iu / 15.0
        x = _lerp(-95.0, 32.0, tu)
        row = []
        for iv in range(14):
            tv = iv / 13.0
            y = _lerp(-47.0, 47.0, tv)
            # Slight casual diagonal fold near head end
            x_eff = x + (8.0 * math.sin(tv * math.pi) if tu > 0.72 else 0.0)
            m_top = mattress_mid_z(_clamp(x_eff, -94.0, 94.0), _clamp(y, -40.0, 40.0)) + 2.4
            if abs(y) <= 39.0:
                fold_wave = 1.6 * math.sin(tu * 11.0 + tv * 5.2) + 0.9 * math.cos(tu * 17.0 - tv * 8.0)
                # Turned-back top cuff ridge near tu=0.92
                cuff = 2.4 * math.exp(-((tu - 0.92) / 0.07) ** 2)
                z = m_top + 2.6 + fold_wave + cuff
            else:
                over = (abs(y) - 39.0) / 8.0
                # Soft ripple overhang drape on sides (deeper on +Y facing room!)
                drop_amp = 16.5 if y > 0 else 12.5
                ripple = 1.8 * math.sin(tu * 15.0 + over * 3.0)
                z = m_top + 2.2 - drop_amp * (over ** 1.45) + ripple
            row.append((x_eff, y, z))
        grid_b.append(row)
    add_thick_cloth_fn(bm, grid_b, thick_cm=2.6, mat_idx=2)

    # 4) Soft pinched rectangular expedition pillow (ZERO cylinder tube!)
    p_nu, p_nv = 12, 14
    p_cx, p_cy = 65.0, 0.0
    p_hx, p_hy = 19.0, 31.0
    # Build closed upper+lower pillow shell with pinched seams & subtle head hollow
    v_top = []
    v_bot = []
    for iu in range(p_nu):
        su = (iu / (p_nu - 1)) * 2.0 - 1.0  # -1..1
        row_t, row_b = [], []
        for iv in range(p_nv):
            sv = (iv / (p_nv - 1)) * 2.0 - 1.0
            # Slight organic pillow-corner ear pinch
            ear = 1.0 + 0.08 * (su * su) * (sv * sv)
            px = p_cx + su * p_hx * ear
            py = p_cy + sv * p_hy * ear
            base_z = mattress_mid_z(_clamp(px, -94.0, 94.0), _clamp(py, -40.0, 40.0)) + 2.5
            # Dome thickness vanishes cleanly at outer stitched perimeter
            prof = max(0.0, (1.0 - su * su) * (1.0 - sv * sv)) ** 0.55
            # Gentle head indentation in center
            indent = -2.2 * math.exp(-((su / 0.48) ** 2 + (sv / 0.42) ** 2))
            wrinkle = 0.65 * math.sin(su * 6.5 + sv * 4.2) * prof
            z_mid = base_z + 5.8
            dz = max(0.35, 6.2 * prof + indent * prof + wrinkle)
            row_t.append(bm.verts.new(ue_to_bl((px, py, z_mid + dz))))
            row_b.append(bm.verts.new(ue_to_bl((px, py, max(base_z - 0.5, z_mid - dz * 0.85)))))
        v_top.append(row_t)
        v_bot.append(row_b)
    for iu in range(p_nu - 1):
        for iv in range(p_nv - 1):
            ft = bm.faces.new((v_top[iu][iv], v_top[iu + 1][iv], v_top[iu + 1][iv + 1], v_top[iu][iv + 1]))
            ft.material_index = 0
            ft.smooth = True
            fb = bm.faces.new((v_bot[iu][iv], v_bot[iu][iv + 1], v_bot[iu + 1][iv + 1], v_bot[iu + 1][iv]))
            fb.material_index = 0
            fb.smooth = True
    # Stitch pillow perimeter seam
    for iu in range(p_nu - 1):
        for ej, flp in ((0, False), (p_nv - 1, True)):
            a, b, c, d = v_top[iu][ej], v_top[iu + 1][ej], v_bot[iu + 1][ej], v_bot[iu][ej]
            f = bm.faces.new((a, d, c, b) if flp else (a, b, c, d))
            f.material_index = 0
    for iv in range(p_nv - 1):
        for ei, flp in ((0, True), (p_nu - 1, False)):
            a, b, c, d = v_top[ei][iv], v_top[ei][iv + 1], v_bot[ei][iv + 1], v_bot[ei][iv]
            f = bm.faces.new((a, d, c, b) if flp else (a, b, c, d))
            f.material_index = 0

    mat_names = [
        "M_CAV_R8_TentCanvas_Quartermaster",
        "M_CAV_R10_MineWeatheredOak",
        "M_CAV_R8_CotWoolBlanket",
        "MI_CAV_Quixel_Rope",
    ]
    return _export_bm(name, bm, mat_names, fbx_path, uv_scale_m=0.80)


def sculpt_firewood_stack_v2(name: str, fbx_path: Path, add_cylinder_fn):
    """Upgraded firewood rack with stout oak chopping block stump & split kindling resting beside it."""
    rng = random.Random(202611308)
    bm = bmesh.new()
    # Twin pairs of driven stakes cradling the stack
    for sx in (-46.0, 46.0):
        for sy in (-22.0, 22.0):
            add_cylinder_fn(bm, (sx, sy, -12.0), (sx + rng.uniform(-2, 2), sy + rng.uniform(-2, 2), 62.0), 3.1, 2.5, segs=8, mat_idx=0)
    # Irregular stacked split firewood logs across 4 tiers
    tiers = [(7.0, 6), (19.0, 5), (30.5, 4), (41.0, 3)]
    for tz, cnt in tiers:
        span = (cnt - 1) * 14.0
        for i in range(cnt):
            lx = -span * 0.5 + i * 14.0 + rng.uniform(-2.2, 2.2)
            r = rng.uniform(5.6, 7.2)
            l_half = rng.uniform(26.0, 32.0)
            add_cylinder_fn(
                bm,
                (lx + rng.uniform(-1.5, 1.5), -l_half, tz + rng.uniform(-0.8, 0.8)),
                (lx + rng.uniform(-1.5, 1.5),  l_half, tz + rng.uniform(-0.8, 0.8)),
                r, r * rng.uniform(0.90, 1.08), segs=9, mat_idx=0, bend_cm=rng.uniform(-1.2, 1.2),
            )
    # Stout weathered oak chopping stump beside stack (+X end)
    add_cylinder_fn(bm, (74.0, -4.0, -14.0), (74.0, -4.0, 38.0), 17.5, 15.2, segs=13, mat_idx=0, bend_cm=0.5)
    # Two freshly split half-logs resting across top & foot of chopping stump
    add_cylinder_fn(bm, (69.0, -14.0, 41.5), (79.0, 12.0, 41.5), 4.2, 3.8, segs=7, mat_idx=0)
    add_cylinder_fn(bm, (60.0, 18.0, 3.8), (88.0, 26.0, 4.2), 4.6, 4.1, segs=7, mat_idx=0)
    return _export_bm(name, bm, ["M_CAV_R10_MineWeatheredOak"], fbx_path, uv_scale_m=0.75)
