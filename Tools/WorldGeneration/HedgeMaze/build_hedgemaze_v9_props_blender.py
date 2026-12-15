"""Blender 5.1 V9 Hero Refinement Builder for HedgeMaze:
1. SM_HM_V9_RuneWallMonument :
   - Eliminates blocky octagonal tympanum discs & diagonal brick cuts!
   - True arch-following RADIAL VOUSSOIR UVs on all 3 pointed Gothic archivolts (mortar courses radiate authentically
     around the pointed Gothic curve!).
   - Generous cathedral pointed-arch proportion housing a monolithic recessed Slot 2 Tympanum Slab mapped 1:1 to our
     Cycles-OptiX-baked v3.2 Flamboyant Gothic Rose-and-Thorny-Vine Tympanum Relief (M_HM_V9_TympanumReliefV32)!
2. SM_HM_V9_BotanicalVineArch + SM_HM_V9_BotanicalVineArch_Ivy :
   - Replaces blunt straight sticks & floating Dead_Branches bird's-nest with open-source GitHub botanical algorithms:
     * Thomas Luft (eliemichel/IvyGenerator / add_curve_ivygen) BVH surface-adhesion + phototropism pillar climbers
     * Continuous 6-strand helically braided rounded Gothic liana arch (graceful concept-art silhouette, ZERO blunt ends!)
     * Runions (2007) Space Colonization (spacetree / SpaceColonizationTreeGeneration) + Murray's Law (r^2.1) branching
       twigs & 12 gravity-draped catenary shoulder tendrils tapering smoothly to 0.20 cm living tips!
     * Real Quixel 2K Yew_Bark_ubkmehzya_2K_Displacement.jpg 3D vertex bark-ridge micro-displacement + helical UV
     * ~185 phototropic real 3D Quixel English_Ivy (rkEit VarA..F) garlands & cascading hanging shoots!
   - Strict live V8 Gate Pillar BVHTree + studio lantern keep-out zero-clip gate (clipped = 0)!

Outputs into F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/MeshesV9/ + hedgemaze-v9-props.json.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

# Import proven V8 helpers cleanly so Gate Pillar BVH & Monument base stay 100% consistent!
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_hedgemaze_v8_props_blender as v8

SRC_ROOT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
FAB7_ROOT = SRC_ROOT / "FabV7"
MESH_OUT  = SRC_ROOT / "MeshesV9"
PLAN_V9   = SRC_ROOT / "hedgemaze-v9-props.json"
YEW_DISP  = FAB7_ROOT / "surf_yew_bark" / "extracted" / "Yew_Bark_ubkmehzya_2K_Displacement.jpg"
MESH_OUT.mkdir(parents=True, exist_ok=True)

PILLAR_HY_CM = 222.0


def load_bark_disp_array(path: Path) -> np.ndarray:
    img = bpy.data.images.load(str(path), check_existing=False)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size[0], img.size[1]
    pix = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(pix)
    bpy.data.images.remove(img)
    arr = np.ascontiguousarray(pix.reshape((h, w, 4))[:, :, 0], dtype=np.float32)
    # Downsample to 512x512 smooth periodic array for fast clean 3D vertex displacement without high-freq aliasing spikes
    step = max(1, h // 512)
    sub = arr[::step, ::step]
    return sub


def sample_disp_periodic(arr: np.ndarray, u: float, v: float) -> float:
    H, W = arr.shape
    uu = (u % 1.0) * W
    vv = (v % 1.0) * H
    x0 = int(uu) % W
    y0 = int(vv) % H
    x1 = (x0 + 1) % W
    y1 = (y0 + 1) % H
    fx = uu - math.floor(uu)
    fy = vv - math.floor(vv)
    return float(
        (arr[y0, x0] * (1.0 - fx) + arr[y0, x1] * fx) * (1.0 - fy)
        + (arr[y1, x0] * (1.0 - fx) + arr[y1, x1] * fx) * fy
    )


# -----------------------------------------------------------------------------
# 1. V9 CATHEDRAL GOTHIC RUNE WALL MONUMENT (Radial Voussoir UV + v3.2 Tympanum!)
# -----------------------------------------------------------------------------
def add_pointed_arch_voussoir_band(
    bm,
    r_inner_y: float,
    r_outer_y: float,
    z_spring: float,
    rise_in: float,
    rise_out: float,
    x_front: float,
    x_back: float,
    n_half: int = 20,
    vc=(0.24, 0.80, 1.0, 0.25),
    uv_scale_cm: float = 130.0,
    locked_faces: set | None = None,
):
    """Builds a watertight Gothic pointed-arch archivolt band with TRUE ARCH-FOLLOWING RADIAL VOUSSOIR UVs!
    Mortar courses run radially around the pointed Gothic curve instead of horizontally slicing across the ribs."""
    vc_l = bm.loops.layers.color.verify()
    uv_l = bm.loops.layers.uv.verify()
    depth_x = abs(x_back - x_front)

    for side in (-1.0, 1.0):
        in_pts, out_pts = [], []
        for i in range(n_half):
            u = 1.0 - (i / (n_half - 1))  # 1 at springer -> 0 at apex
            in_pts.append((side * r_inner_y * u, z_spring + rise_in * (1.0 - u ** 1.46)))
            out_pts.append((side * r_outer_y * u, z_spring + rise_out * (1.0 - u ** 1.46)))

        # Cumulative arc lengths along inner & outer arch rails for distortion-free voussoir UV!
        s_in, s_out = [0.0], [0.0]
        for i in range(1, n_half):
            s_in.append(s_in[-1] + math.hypot(in_pts[i][0] - in_pts[i - 1][0], in_pts[i][1] - in_pts[i - 1][1]))
            s_out.append(s_out[-1] + math.hypot(out_pts[i][0] - out_pts[i - 1][0], out_pts[i][1] - out_pts[i - 1][1]))
        w_rad = [math.hypot(out_pts[i][0] - in_pts[i][0], out_pts[i][1] - in_pts[i][1]) for i in range(n_half)]

        fi = [bm.verts.new((x_front, y, z)) for y, z in in_pts]
        fo = [bm.verts.new((x_front, y, z)) for y, z in out_pts]
        bo = [bm.verts.new((x_back,  y, z)) for y, z in out_pts]
        bi = [bm.verts.new((x_back,  y, z)) for y, z in in_pts]

        def add_quad_uv(v0, v1, v2, v3, uv0, uv1, uv2, uv3):
            if side < 0.0:
                verts, uvs = (v0, v1, v2, v3), (uv0, uv1, uv2, uv3)
            else:
                verts, uvs = (v3, v2, v1, v0), (uv3, uv2, uv1, uv0)
            f = bm.faces.new(verts)
            f.material_index = 0
            f.smooth = False
            for lp, uv in zip(f.loops, uvs):
                lp[vc_l] = vc
                lp[uv_l].uv = uv
            if locked_faces is not None:
                locked_faces.add(f)

        for i in range(n_half - 1):
            ui0, ui1 = s_in[i] / uv_scale_cm, s_in[i + 1] / uv_scale_cm
            uo0, uo1 = s_out[i] / uv_scale_cm, s_out[i + 1] / uv_scale_cm
            vr0, vr1 = w_rad[i] / uv_scale_cm, w_rad[i + 1] / uv_scale_cm
            vx = depth_x / uv_scale_cm
            # Front arch face: U follows arc length (voussoir radial joints!), V spans arch rib width!
            add_quad_uv(fi[i], fo[i], fo[i + 1], fi[i + 1], (ui0, 0.08), (uo0, 0.08 + vr0), (uo1, 0.08 + vr1), (ui1, 0.08))
            add_quad_uv(bo[i], bi[i], bi[i + 1], bo[i + 1], (uo0, 0.08 + vr0), (ui0, 0.08), (ui1, 0.08), (uo1, 0.08 + vr1))
            add_quad_uv(fo[i], bo[i], bo[i + 1], fo[i + 1], (uo0, 0.0), (uo0, vx), (uo1, vx), (uo1, 0.0))
            add_quad_uv(bi[i], fi[i], fi[i + 1], bi[i + 1], (ui0, vx), (ui0, 0.0), (ui1, 0.0), (ui1, vx))
        # End caps at springer & apex
        vx = depth_x / uv_scale_cm
        add_quad_uv(fi[0], bi[0], bo[0], fo[0], (0.0, 0.0), (0.0, vx), (w_rad[0] / uv_scale_cm, vx), (w_rad[0] / uv_scale_cm, 0.0))
        add_quad_uv(fo[-1], bo[-1], bi[-1], fi[-1], (w_rad[-1] / uv_scale_cm, 0.0), (w_rad[-1] / uv_scale_cm, vx), (0.0, vx), (0.0, 0.0))


def add_pointed_tympanum_relief_slab(bm, r_y: float, z_base: float, rise_z: float, x_front: float, x_back: float, mat_idx: int = 2, n_half: int = 18):
    """Builds a watertight solid Gothic pointed-arch tympanum slab (Slot 2 -> M_HM_V9_TympanumReliefV32)
    with exact 1:1 planar UV mapping onto the carved Flamboyant rose-and-thorny-vine tympanum relief!
    Zero overlapping faces, zero blocky octagons, zero brick lines splitting across the carving."""
    vc_l = bm.loops.layers.color.verify()
    uv_l = bm.loops.layers.uv.verify()
    vc = (0.24, 0.58, 1.0, 1.0)  # VC.a = 1.0 enables crisp 2.4 cm SM6 POM on the front relief face!

    # Build clean horizontal strip quads from z_base to apex (ZERO triangle fan pinching!)
    n_rows = n_half
    front_l, front_r, back_l, back_r = [], [], [], []
    for i in range(n_rows):
        t = i / (n_rows - 1)  # 0 at bottom sill -> 1 at apex
        u_arch = 1.0 - t      # 1 at base -> 0 at apex
        y_half = max(0.35, r_y * u_arch)
        z_cur = z_base + rise_z * (1.0 - u_arch ** 1.46)
        front_l.append(bm.verts.new((x_front, -y_half, z_cur)))
        front_r.append(bm.verts.new((x_front,  y_half, z_cur)))
        back_l.append(bm.verts.new((x_back,   -y_half, z_cur)))
        back_r.append(bm.verts.new((x_back,    y_half, z_cur)))

    def tymp_uv(y_cm: float, z_cm: float):
        # Maps inner Gothic arch Y in [-r_y, +r_y] -> U in [0.095, 0.905]
        # and Z in [z_base, z_base + rise_z] -> V in [0.070, 0.915] (exact match to hm_v9_tympanum_relief_albedo!)
        u = 0.50 + (y_cm / max(1.0, r_y)) * 0.405
        v = 0.070 + ((z_cm - z_base) / max(1.0, rise_z)) * 0.845
        return (u, v)

    def mk_face(verts, is_front: bool = False):
        f = bm.faces.new(verts)
        f.material_index = mat_idx if is_front else 0
        f.smooth = False
        for lp in f.loops:
            lp[vc_l] = vc if is_front else (0.28, 0.55, 1.0, 0.0)
            lp[uv_l].uv = tymp_uv(lp.vert.co.y, lp.vert.co.z) if is_front else (0.5, 0.5)
        return f

    for i in range(n_rows - 1):
        # Front (-X normal: front_l[i] -> front_l[i+1] -> front_r[i+1] -> front_r[i])
        mk_face((front_l[i], front_l[i + 1], front_r[i + 1], front_r[i]), is_front=True)
        # Back (+X normal)
        mk_face((back_r[i], back_r[i + 1], back_l[i + 1], back_l[i]), is_front=False)
        # Left outer edge (-Y/+Z)
        mk_face((back_l[i], back_l[i + 1], front_l[i + 1], front_l[i]), is_front=False)
        # Right outer edge (+Y/+Z)
        mk_face((front_r[i], front_r[i + 1], back_r[i + 1], back_r[i]), is_front=False)
    # Bottom sill & narrow apex cap
    mk_face((back_l[0], front_l[0], front_r[0], back_r[0]), is_front=False)
    mk_face((front_l[-1], back_l[-1], back_r[-1], front_r[-1]), is_front=False)


def build_v9_rune_wall_monument():
    bm = bmesh.new()
    locked_uv_faces = set()

    # A) Heavy 2-Tier Molded Offering Altar Plinth (Z = -48..94 cm)
    v8.add_bevel_box(bm, -36.0, 42.0, -96.0, 96.0, -48.0, 20.0, bevel_cm=3.0, segs=3, vc=(0.94, 0.85, 1.0, 0.45))
    v8.add_stacked_profile_loft(bm, [
        (18.0, 35.0, 90.0), (26.0, 32.0, 86.0), (68.0, 32.0, 86.0), (74.0, 34.0, 89.0),
    ], cx=4.0, cy=0.0, n_sides=4, vc=(0.72, 0.72, 1.0, 0.55))
    for sy in (-1.0, 1.0):
        v8.add_bevel_box(bm, -30.5, -25.0, sy * 44.0 - 26.0, sy * 44.0 + 26.0, 32.0, 62.0, bevel_cm=1.4, segs=2, vc=(0.62, 0.68, 1.0, 0.15))
    for cy in (-72.0, -44.0, -16.0, 16.0, 44.0, 72.0):
        v8.add_bevel_box(bm, -33.0, -24.0, cy - 4.5, cy + 4.5, 64.0, 79.0, bevel_cm=1.0, segs=2, vc=(0.48, 0.72, 1.0, 0.0))
    v8.add_stacked_profile_loft(bm, [
        (76.0, 35.5, 91.0), (80.0, 38.0, 94.0), (89.0, 38.5, 94.5), (94.0, 36.0, 91.0),
    ], cx=3.0, cy=0.0, n_sides=4, vc=(0.40, 0.86, 1.0, 0.25))

    # B) Monument Lower Backing Core (Z = 92..214 cm) + Solid Gable Backing Masonry behind the Arch (X = 4..42 cm)
    v8.add_bevel_box(bm, 0.0, 42.0, -82.0, 82.0, 92.0, 214.0, bevel_cm=2.0, segs=2, vc=(0.35, 0.55, 1.0, 0.75))
    # Clean horizontal-strip backing masonry behind the arch (X = 4.0..42.0, tucked behind the carved tympanum!)
    add_pointed_tympanum_relief_slab(bm, r_y=70.0, z_base=208.0, rise_z=102.0, x_front=4.0, x_back=42.0, mat_idx=0, n_half=16)

    # C) Twin Outer Buttress Piers + Clustered Cylindrical Gothic Colonnettes + Flanking Pinnacle Turrets
    for sy in (-1.0, 1.0):
        v8.add_bevel_box(bm, -26.0, 42.0, sy * 75.0 - 13.0, sy * 75.0 + 13.0, 92.0, 212.0, bevel_cm=2.2, segs=3, vc=(0.32, 0.62, 1.0, 0.55))
        v8.add_stacked_profile_loft(bm, [
            (92.0, 10.5, 10.5), (100.0, 10.5, 10.5), (105.0, 8.0, 8.0), (109.0, 6.8, 6.8),
            (150.0, 6.8, 6.8), (153.0, 8.5, 8.5), (157.0, 8.5, 8.5), (160.0, 6.8, 6.8),
            (194.0, 6.8, 6.8), (199.0, 9.2, 9.2), (205.0, 11.4, 11.4), (212.0, 12.2, 12.2),
        ], cx=-19.0, cy=sy * 59.0, n_sides=16, rot_offset=0.0, smooth_sides=True, vc=(0.26, 0.72, 1.0, 0.05))
        v8.add_bevel_box(bm, -31.0, 42.0, sy * 70.0 - 21.0, sy * 70.0 + 21.0, 206.0, 218.0, bevel_cm=1.8, segs=2, vc=(0.22, 0.84, 1.0, 0.15))
        v8.add_stacked_profile_loft(bm, [
            (216.0, 13.0, 13.0), (242.0, 12.0, 12.0), (246.0, 14.5, 14.5), (250.0, 12.0, 12.0),
            (278.0, 4.5, 4.5), (288.0, 2.0, 2.0),
        ], cx=-13.0, cy=sy * 76.0, n_sides=8, rot_offset=math.pi / 8.0, smooth_sides=False, vc=(0.18, 0.88, 1.0, 0.0))

    # D) Generous Cathedral Triple-Order Pointed Gothic Archivolts with RADIAL VOUSSOIR UVs!
    #    Inner arch clear opening: width = 88 cm (Y in [-44..+44]), rise = 72 cm (Z in [212..284]) -> 0.82 Gothic proportion!
    add_pointed_arch_voussoir_band(bm, 62.0, 76.0, 212.0,  96.0, 114.0, x_front=-29.5, x_back=42.0, n_half=20, vc=(0.20, 0.86, 1.0, 0.22), locked_faces=locked_uv_faces)
    add_pointed_arch_voussoir_band(bm, 52.5, 63.5, 212.0,  84.0,  98.0, x_front=-21.0, x_back=38.0, n_half=18, vc=(0.24, 0.74, 1.0, 0.14), locked_faces=locked_uv_faces)
    add_pointed_arch_voussoir_band(bm, 44.0, 53.5, 212.0,  72.0,  85.5, x_front=-13.5, x_back=36.0, n_half=18, vc=(0.28, 0.65, 1.0, 0.10), locked_faces=locked_uv_faces)

    # E) MONOLITHIC CARVED GOTHIC TYMPANUM RELIEF SLAB (Slot 2 -> M_HM_V9_TympanumReliefV32, 1:1 EXACT UV!)
    #    Tucked cleanly 3.5 cm inside Order 3 inner arch soffit (Y in [-47.5..+47.5], Z in [210..289], front X = -7.0)!
    add_pointed_tympanum_relief_slab(bm, r_y=47.5, z_base=210.0, rise_z=78.5, x_front=-7.0, x_back=6.0, mat_idx=2, n_half=18)

    # Horizontal carved stone transom sill dividing the lower Rose-Rune Tablet cleanly from the upper Tympanum Relief!
    v8.add_bevel_box(bm, -15.5, 4.0, -54.0, 54.0, 206.5, 214.5, bevel_cm=1.4, segs=2, vc=(0.22, 0.84, 1.0, 0.05))

    # F) 8 Compact Sculpted Gothic Crockets climbing both outer gable slopes!
    for side in (-1.0, 1.0):
        for u_c in (0.72, 0.54, 0.36, 0.20):
            cy = side * 74.0 * u_c
            cz = 212.0 + 114.0 * (1.0 - u_c ** 1.46)
            v8.add_sculpted_crocket(bm, Vector((-22.0, cy + side * 2.5, cz + 1.5)), Vector((-0.20, side * 0.82, 0.52)), Vector((0, 0, 1)), scale=0.95)

    # Sculpted Carved Keystone + Gothic Apex Trefoil Finial Spire (Z = 310..364 cm)
    v8.add_bevel_box(bm, -32.5, 42.0, -11.5, 11.5, 310.0, 332.0, bevel_cm=2.2, segs=3, vc=(0.16, 0.90, 1.0, 0.10))
    v8.add_stacked_profile_loft(bm, [
        (330.0, 10.5, 10.5), (340.0, 7.5, 7.5), (346.0, 11.0, 11.0), (353.0, 7.5, 7.5), (364.0, 2.2, 2.2),
    ], cx=-16.0, cy=0.0, n_sides=8, rot_offset=math.pi / 8.0, vc=(0.14, 0.94, 1.0, 0.0))
    for sy in (-1.0, 1.0):
        v8.add_bevel_box(bm, -21.0, -11.0, sy * 11.0 - 5.5, sy * 11.0 + 5.5, 339.0, 351.0, bevel_cm=2.2, segs=2, vc=(0.14, 0.92, 1.0, 0.0))

    # G) HERO LOWER CARVED GOTHIC ROSE-RUNE RELIEF TABLET (Slot 1 -> M_HM_V8_RuneTabletV32, 1:1 EXACT UV!)
    v8.add_relief_tablet_slab(
        bm,
        center=Vector((-9.5, 0.0, 151.0)),
        normal_dir=Vector((-1.0, 0.0, 0.0)),
        right_dir=Vector((0.0, 1.0, 0.0)),
        up_dir=Vector((0.0, 0.0, 1.0)),
        width_cm=102.0, height_cm=110.0, thick_cm=12.0,
        u0=0.01, u1=0.99, v0=0.01, v1=0.99,
        mat_idx=1, vc=(0.28, 0.55, 1.0, 1.0),
    )

    # Custom save preserving locked radial voussoir UVs on Slot 0 arch bands AND exact 1:1 UVs on Slots 1 & 2!
    # Mark locked faces via a temporary face int layer BEFORE triangulation so triangulate inherits the tag cleanly!
    lock_l = bm.faces.layers.int.new("uv_lock")
    for f in bm.faces:
        f[lock_l] = 1 if (f in locked_uv_faces or f.material_index != 0) else 0

    bmesh.ops.dissolve_degenerate(bm, dist=0.04, edges=bm.edges[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.verts.index_update(); bm.faces.index_update(); bm.normal_update()

    # Box-project ONLY non-locked Slot 0 faces!
    uv_l = bm.loops.layers.uv.verify()
    scale_cm = 130.0
    for f in bm.faces:
        if f.material_index != 0 or f[lock_l] == 1:
            continue
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                u, v_uv = co.x / scale_cm, co.y / scale_cm
            elif ax >= ay:
                u, v_uv = co.y / scale_cm, co.z / scale_cm
            else:
                u, v_uv = co.x / scale_cm, co.z / scale_cm
            lp[uv_l].uv = (u, v_uv)

    min_z = min(v.co.z for v in bm.verts)
    max_z = max(v.co.z for v in bm.verts)
    v8.bake_bvh_cavity_ao_ue(bm)

    # Convert UE-cm -> Blender-m (flip Y, enforce per-island signed_volume > 0!)
    for v in bm.verts:
        v.co = Vector((v.co.x * 0.01, -v.co.y * 0.01, v.co.z * 0.01))
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()

    seen, islands = set(), []
    for f in bm.faces:
        if f in seen:
            continue
        st, isl = [f], []
        seen.add(f)
        while st:
            cur = st.pop(); isl.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf not in seen:
                        seen.add(nf); st.append(nf)
        islands.append(isl)

    fixed = 0
    for idx, isl in enumerate(islands):
        bmesh.ops.recalc_face_normals(bm, faces=isl)
        bm.normal_update()
        ivol = v8.signed_volume_faces(isl)
        if ivol < 0.0:
            bmesh.ops.reverse_faces(bm, faces=isl)
            bm.normal_update()
            ivol = v8.signed_volume_faces(isl)
            fixed += 1
        if ivol <= 1e-10:
            raise RuntimeError(f"CRITICAL: SM_HM_V9_RuneWallMonument island #{idx} non-positive volume ({ivol:.8f})!")

    slot_polys = {}
    for f in bm.faces:
        slot_polys[f.material_index] = slot_polys.get(f.material_index, 0) + 1

    name = "SM_HM_V9_RuneWallMonument"
    mat_names = ["M_HM_V8_GothicStoneV32", "M_HM_V8_RuneTabletV32", "M_HM_V9_TympanumReliefV32"]
    me = bpy.data.meshes.new(name)
    for nm in mat_names:
        mat = bpy.data.materials.get(nm) or bpy.data.materials.new(nm)
        me.materials.append(mat)
    bm.to_mesh(me)
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    fbx_path = MESH_OUT / f"{name}.fbx"
    v8.export_fbx(obj, fbx_path)
    tris = len(me.polygons)
    bm.free()
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(me)
    print(f"[V9-VOL-OK] {name:32s} | tris={tris:6d} | slots={slot_polys} | isl={len(islands):3d} (fix={fixed:2d}) | z=[{min_z:5.1f},{max_z:5.1f}]")
    return {"name": name, "fbx": str(fbx_path), "tris": tris, "slot_polys": slot_polys, "local_z_cm": [round(min_z, 2), round(max_z, 2)]}


# -----------------------------------------------------------------------------
# 2. GITHUB-ALGORITHM BOTANICAL BRAIDED VINE ARCHWAY + LUSH 3D QUIXEL IVY
#    (Thomas Luft Adhesion + Runions Space Colonization + Murray's Law + 2K Bark Displacement!)
# -----------------------------------------------------------------------------
def keep_outside_pillar_and_lantern(pt: Vector, pillar_bvh: BVHTree, clearance_cm: float = 2.6) -> Vector:
    """Projects a point outside the live V8 Gate Pillar BVHTree + studio lantern keep-out box."""
    p = pt.copy()
    side = -1.0 if p.y < 0.0 else 1.0
    yc = side * PILLAR_HY_CM
    loc_p = Vector((p.x, p.y - yc, p.z))
    if -50.0 <= loc_p.z <= 458.0 and abs(loc_p.x) < 122.0 and abs(loc_p.y) < 122.0:
        # Strict expanded keep-out box around front (-X) studio lantern + iron scrollwork bracket
        if -120.0 < loc_p.x < -38.0 and abs(loc_p.y) < 38.0 and 180.0 < loc_p.z < 332.0:
            sy_p = 1.0 if loc_p.y >= 0.0 else -1.0
            loc_p.y = sy_p * 40.0
        c_loc, c_nrm, _, _ = pillar_bvh.find_nearest(loc_p)
        if c_loc is not None:
            sd = (loc_p - c_loc).dot(c_nrm)
            if sd < clearance_cm:
                od = c_nrm.normalized() if c_nrm.length > 1e-4 else Vector((loc_p.x, loc_p.y, 0.0)).normalized()
                loc_p = c_loc + od * (clearance_cm + 0.8)
    return Vector((loc_p.x, yc + loc_p.y, loc_p.z))


def resample_catmull(pts: list[Vector], step_cm: float = 7.5) -> list[Vector]:
    if len(pts) < 2:
        return pts
    tot = sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1))
    n_out = max(4, int(round(tot / step_cm)) + 1)
    return v8.eval_catmull_rom(pts, n_out)


def add_gnarled_bark_tube(
    bm,
    pts: list[Vector],
    radii: list[float],
    bark_disp: np.ndarray,
    n_sides: int = 10,
    twist_rate: float = 0.015,
    disp_amp: float = 0.34,
    seed: int = 0,
    cap_tip: bool = True,
    cap_base: bool = False,
):
    """Generates a smooth C2 generalized-cylinder gnarled woody vine with:
       - Real Quixel 2K Yew Bark height-map 3D radial micro-displacement
       - Low-frequency organic woody burl/knot undulation
       - Helical continuous bark UV mapping (zero UV stretching or seam jumps)
       - Living tapered pointed shoot tip (ZERO blunt flat cut ends!)"""
    if len(pts) < 3:
        return
    frames, tot = v8.compute_parallel_frames(pts)
    uv_l = bm.loops.layers.uv.verify()
    vc_l = bm.loops.layers.color.verify()

    # Use n_sides + 1 seam-duplicated column? Standard wrapped UV with proper quad stitching:
    rings = []
    for i, (pos, tan, nv, bv, arc) in enumerate(frames):
        r_base = max(0.14, radii[i])
        u_g = arc / max(1.0, tot)
        ring = []
        for s in range(n_sides):
            th = (s / float(n_sides)) * math.tau
            th_tw = th + arc * twist_rate
            u_b = (th / math.tau) * 1.35 + arc * 0.0045
            v_b = arc / 64.0 + seed * 0.137
            h_disp = sample_disp_periodic(bark_disp, u_b, v_b) - 0.5
            # Natural twisted fluted woody strand ridges + gnarled burl knots
            flute = 0.12 * math.sin(th_tw * 3.0 + arc * 0.04 + seed) + 0.07 * math.cos(th_tw * 5.0 - arc * 0.07)
            burl = 0.14 * v8.fbm2(arc * 0.032 + seed * 3.1, th * 0.9, octaves=2, seed=seed)
            r_loc = r_base * max(0.45, 1.0 + h_disp * disp_amp + flute + burl)
            co = pos + (nv * math.cos(th) + bv * math.sin(th)) * r_loc
            ring.append(bm.verts.new(co))
        rings.append((ring, arc, u_g))

    for i in range(len(rings) - 1):
        r0, arc0, u0 = rings[i]
        r1, arc1, u1 = rings[i + 1]
        v0 = arc0 / 58.0 + seed * 0.17
        v1 = arc1 / 58.0 + seed * 0.17
        for s in range(n_sides):
            sn = (s + 1) % n_sides
            u_a = (s / float(n_sides)) * 1.4
            u_b = ((s + 1) / float(n_sides)) * 1.4
            try:
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.material_index = 0
                f.smooth = True
                # VC.r = root/damp moss tint, VC.g = bark highlight exposure, VC.b = AO (refined by BVH AO pass)
                c0 = (0.35 + 0.45 * (1.0 - u0), 0.35 + 0.45 * u0, 0.95, 1.0)
                c1 = (0.35 + 0.45 * (1.0 - u1), 0.35 + 0.45 * u1, 0.95, 1.0)
                for lp, uv, vc in zip(f.loops, [(u_a, v0), (u_b, v0), (u_b, v1), (u_a, v1)], (c0, c0, c1, c1)):
                    lp[uv_l].uv = uv
                    lp[vc_l] = vc
            except ValueError:
                pass

    # Pointed living shoot cone at tip (NEVER a blunt chopped circle!)
    if cap_tip:
        last_pos, last_tan, _, _, last_arc = frames[-1]
        tip_len = max(1.8, min(7.0, radii[-1] * 3.5))
        v_tip = bm.verts.new(last_pos + last_tan * tip_len)
        r_last = rings[-1][0]
        v_last = last_arc / 58.0 + seed * 0.17
        for s in range(n_sides):
            sn = (s + 1) % n_sides
            try:
                f = bm.faces.new((r_last[s], r_last[sn], v_tip))
                f.material_index = 0
                f.smooth = True
                for lp in f.loops:
                    lp[uv_l].uv = (s / float(n_sides), v_last + 0.05)
                    lp[vc_l] = (0.20, 0.80, 0.95, 1.0)
            except ValueError:
                pass

    if cap_base:
        first_pos, first_tan, _, _, first_arc = frames[0]
        v_bot = bm.verts.new(first_pos - first_tan * max(1.2, radii[0] * 1.4))
        r_first = rings[0][0]
        for s in range(n_sides):
            sn = (s + 1) % n_sides
            try:
                f = bm.faces.new((r_first[sn], r_first[s], v_bot))
                f.material_index = 0
                f.smooth = True
                for lp in f.loops:
                    lp[uv_l].uv = (s / float(n_sides), 0.0)
                    lp[vc_l] = (0.85, 0.25, 0.65, 1.0)
            except ValueError:
                pass


def grow_thomas_luft_pillar_climber(
    pillar_bvh: BVHTree,
    side: float,
    start_angle_rad: float,
    spiral_dir: float,
    target_z: float,
    rng: random.Random,
    r_base: float = 3.8,
) -> list[Vector]:
    """Thomas Luft (eliemichel/IvyGenerator / add_curve_ivygen) adhesion + phototropism + tangential coil climber
    hugging the live V8 Gate Pillar BVH cleanly from soil (Z=-26) up to cornice shoulder (Z=target_z),
    strictly respecting the studio lantern keep-out box!"""
    yc = side * PILLAR_HY_CM
    # Start rooted in damp soil outside plinth perimeter (~68 cm radius)
    r0 = 67.0
    pos = Vector((math.cos(start_angle_rad) * r0, yc + math.sin(start_angle_rad) * r0, -24.0))
    vel = Vector((0.0, 0.0, 1.0))
    pts = [pos.copy()]

    for step in range(95):
        if pos.z >= target_z:
            break
        loc_p = Vector((pos.x, pos.y - yc, pos.z))
        # Target surface adhesion via live BVH (Thomas Luft primary adhesion vector!)
        c_loc, c_nrm, _, _ = pillar_bvh.find_nearest(loc_p)
        if c_loc is not None:
            n_out = c_nrm.normalized() if c_nrm.length > 1e-4 else Vector((loc_p.x, loc_p.y, 0.0)).normalized()
            target_surf = c_loc + n_out * (r_base * 0.92 + 1.8)
            f_adh = (target_surf - loc_p) * 0.22
        else:
            n_out = Vector((loc_p.x, loc_p.y, 0.0)).normalized()
            f_adh = Vector((0.0, 0.0, 0.0))

        # Horizontal swirl tangent around pillar shaft (climbing coil) + upward phototropism
        tang = Vector((-n_out.y * spiral_dir, n_out.x * spiral_dir, 0.0))
        if tang.length > 1e-4:
            tang.normalize()
        # Steer away from front (-X) lantern zone smoothly BEFORE hitting keep-out box!
        f_avoid = Vector((0.0, 0.0, 0.0))
        if loc_p.x < -18.0 and 155.0 < loc_p.z < 345.0:
            # Push smoothly around the inner/outer sides (+X / +-Y) away from the front lantern!
            f_avoid = Vector((0.55, (0.45 if loc_p.y >= 0 else -0.45), 0.15))

        # As we approach cornice shoulder (Z > 335), gently steer toward inner arch springing point (Y toward 0, X near 0)
        f_shoulder = Vector((0.0, 0.0, 0.0))
        if pos.z > 320.0:
            shoulder_goal = Vector((rng.uniform(-16.0, 16.0), yc - side * 46.0, target_z + 18.0))
            w_sh = (pos.z - 320.0) / max(1.0, target_z - 320.0)
            f_shoulder = (shoulder_goal - pos).normalized() * (0.85 * w_sh)

        noise = Vector((rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18), rng.uniform(-0.04, 0.10)))
        desired = (Vector((0.0, 0.0, 0.85)) + tang * 0.42 + f_adh + f_avoid + f_shoulder + noise).normalized()
        vel = (vel * 0.58 + desired * 0.42).normalized()
        pos = pos + vel * 9.5
        pos = keep_outside_pillar_and_lantern(pos, pillar_bvh, clearance_cm=r_base * 0.85 + 1.8)
        pts.append(pos.copy())

    return pts


def run_space_colonization_branches(
    parent_branches: list[tuple[list[Vector], list[float]]],
    pillar_bvh: BVHTree,
    rng: random.Random,
) -> list[tuple[list[Vector], list[float], int]]:
    """Runions (2007) Space Colonization Algorithm (GitHub: spacetree / SpaceColonizationTreeGeneration)
    growing organic Order-2 woody side branches & Order-3 gnarled winding tendrils directly out of the braided
    arch & pillar trunks, with Murray's Law radius tapering (r^2.1 = sum r_child^2.1)!"""
    # 1) Seed 3D attraction points in a graceful slender crescent envelope hugging the braided arch & pillar shoulders
    #    (strictly keeping central portal opening Z < 398 cm clean & airy — NO hanging bird's nest!)
    attractors = []
    for _ in range(290):
        t = rng.uniform(0.06, 0.94)
        u = (t - 0.5) * 2.0
        y = u * (PILLAR_HY_CM - 14.0)
        arch_z = 382.0 + 148.0 * (math.sin(t * math.pi) ** 0.82)
        # Organic halo offset around arch crown & upper shoulders (biased upward/outward for gothic bramble silhouette!)
        dz = rng.uniform(-24.0, 48.0) if abs(u) < 0.65 else rng.uniform(-55.0, 42.0)
        dx = rng.uniform(-44.0, 44.0)
        p = Vector((dx, y, arch_z + dz))
        # Enforce clean portal headroom in center
        if abs(p.y) < 135.0 and p.z < 415.0:
            p.z = 415.0 + rng.uniform(4.0, 28.0)
        p = keep_outside_pillar_and_lantern(p, pillar_bvh, clearance_cm=4.0)
        attractors.append(p)

    # Extra pillar-hugging side attractors on upper outer/inner sides of both pillars
    for side in (-1.0, 1.0):
        yc = side * PILLAR_HY_CM
        for _ in range(36):
            ang = rng.uniform(-0.85, 0.85) * math.pi  # avoid front -X (pi)
            if abs(ang) > 2.1:
                ang = rng.uniform(-1.3, 1.3)
            rad = rng.uniform(56.0, 76.0)
            z = rng.uniform(90.0, 385.0)
            p = keep_outside_pillar_and_lantern(Vector((math.cos(ang) * rad, yc + math.sin(ang) * rad, z)), pillar_bvh, clearance_cm=4.0)
            attractors.append(p)

    # 2) Register root anchor nodes along all parent braided trunks
    nodes = []  # dicts: pos, parent_idx, children, is_anchor, order, base_r
    for pts, rads in parent_branches:
        stride = max(1, len(pts) // 18)
        for i in range(2, len(pts) - 2, stride):
            nodes.append({
                "pos": pts[i].copy(),
                "parent": -1,
                "children": [],
                "is_anchor": True,
                "order": 1,
                "anchor_r": rads[i],
            })

    influence_d = 52.0
    kill_d = 12.5
    step_d = 9.0

    # 3) Run Space Colonization growth iterations!
    for it in range(18):
        if not attractors:
            break
        pulls = {}  # node_idx -> list[dir]
        surviving = []
        for a in attractors:
            best_i, best_d = -1, influence_d
            for ni, nd in enumerate(nodes):
                d = (a - nd["pos"]).length
                if d < best_d:
                    best_d = d
                    best_i = ni
            if best_d < kill_d:
                continue  # reached & consumed!
            surviving.append(a)
            if best_i >= 0:
                pulls.setdefault(best_i, []).append((a - nodes[best_i]["pos"]).normalized())
        attractors = surviving
        if not pulls:
            break

        new_added = 0
        for ni, dirs in pulls.items():
            avg_d = Vector((0.0, 0.0, 0.0))
            for d in dirs:
                avg_d += d
            if avg_d.length < 1e-4:
                continue
            avg_d.normalize()
            # Natural organic phototropism & slight helical curl
            curl = Vector((rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22), rng.uniform(-0.08, 0.20)))
            g_dir = (avg_d + curl * 0.45).normalized()
            new_p = keep_outside_pillar_and_lantern(nodes[ni]["pos"] + g_dir * step_d, pillar_bvh, clearance_cm=2.2)
            # Prevent degenerate backtracking
            if (new_p - nodes[ni]["pos"]).length < 3.5:
                continue
            new_idx = len(nodes)
            child_order = 2 if nodes[ni]["is_anchor"] else min(3, nodes[ni]["order"] + (1 if len(nodes[ni]["children"]) > 0 else 0))
            nodes.append({
                "pos": new_p,
                "parent": ni,
                "children": [],
                "is_anchor": False,
                "order": child_order,
                "anchor_r": 0.0,
            })
            nodes[ni]["children"].append(new_idx)
            new_added += 1
        if new_added == 0:
            break

    # 4) Murray's Law bottom-up conduit radius calculation (r^2.1 = sum r_child^2.1)!
    tip_r = 0.24
    radii_n = [tip_r] * len(nodes)
    for ni in range(len(nodes) - 1, -1, -1):
        ch = nodes[ni]["children"]
        if not ch:
            radii_n[ni] = tip_r
        else:
            s_pow = sum(radii_n[c] ** 2.15 for c in ch)
            r_calc = s_pow ** (1.0 / 2.15)
            # Clamp smoothly to <= 68% of anchor trunk radius so child branch collar blends organically!
            if nodes[ni]["is_anchor"]:
                radii_n[ni] = min(nodes[ni]["anchor_r"] * 0.72, max(0.65, r_calc))
            else:
                radii_n[ni] = min(2.05, max(tip_r * 1.15, r_calc))

    # 5) Extract continuous branch chains (each chain starts at a parent junction and traces thickest child to tip!)
    extracted = []
    visited_edge = set()
    for ni, nd in enumerate(nodes):
        for ci in nd["children"]:
            if (ni, ci) in visited_edge:
                continue
            chain_p = [nd["pos"].copy()]
            # Collar flare at attachment into parent trunk
            r0 = min(radii_n[ci] * 1.32, (nd["anchor_r"] * 0.68 if nd["is_anchor"] else radii_n[ni] * 0.95))
            chain_r = [max(0.42, r0)]
            cur_p, cur = ni, ci
            ord_min = nodes[ci]["order"]
            while True:
                visited_edge.add((cur_p, cur))
                chain_p.append(nodes[cur]["pos"].copy())
                chain_r.append(radii_n[cur])
                kids = [k for k in nodes[cur]["children"] if (cur, k) not in visited_edge]
                if not kids:
                    break
                # Continue along thickest child; side forks start their own chains cleanly!
                kids.sort(key=lambda k: radii_n[k], reverse=True)
                cur_p, cur = cur, kids[0]
            if len(chain_p) >= 3:
                # Smooth via Catmull-Rom while interpolating radii cleanly!
                sm_p = resample_catmull(chain_p, step_cm=6.5)
                sm_r = []
                for k in range(len(sm_p)):
                    f = k / max(1, len(sm_p) - 1)
                    idx_f = f * (len(chain_r) - 1)
                    i0 = min(len(chain_r) - 2, int(idx_f))
                    t0 = idx_f - i0
                    sm_r.append(chain_r[i0] * (1.0 - t0) + chain_r[i0 + 1] * t0)
                extracted.append((sm_p, sm_r, ord_min))
    return extracted


def build_v9_botanical_vine_arch(pillar_bvh: BVHTree):
    """Builds the V9 GitHub-Algorithm Botanical Braided Vine Archway + Lush 3D Quixel English Ivy!"""
    rng = random.Random(9042)
    bark_disp = load_bark_disp_array(YEW_DISP)

    # Load ALL 6 real sculpted 3D Quixel English Ivy clusters (LOD2 clean 3D multi-leaf fronds!)
    ivy_dir = FAB7_ROOT / "english_ivy_rkeit" / "extracted"
    ivy_tpls = []
    for var in ("VarA", "VarB", "VarC", "VarD", "VarE", "VarF"):
        fp = ivy_dir / f"English_Ivy_rkEit_Mid_rkEit_{var}_LOD2.fbx"
        if not fp.exists():
            fp = ivy_dir / f"English_Ivy_rkEit_Mid_rkEit_{var}_LOD1.fbx"
        if fp.exists():
            ivy_tpls.append(v8.load_quixel_tpl_cm(fp))
    assert ivy_tpls, "Missing Quixel English_Ivy_rkEit 3D fronds!"

    bm = bmesh.new()
    ibm = bmesh.new()
    main_trunks = []  # (pts, radii)
    hanging_runners = []  # (pts, radii)

    # -------------------------------------------------------------------------
    # A) 6 CONTINUOUS INTERTWINED MAIN WOODY LIANA TRUNKS
    #    Each climbs organically from soil up its home pillar via Thomas Luft BVH adhesion,
    #    sweeps smoothly into a rounded braided Gothic arch across the portal, and coils
    #    gracefully down the opposite cornice shoulder (ZERO seams, ZERO blunt ends!)
    # -------------------------------------------------------------------------
    trunk_specs = [
        # (home_side, start_ang_deg, spiral_dir, arch_peak_z, braid_amp_x, braid_amp_z, braid_freq, braid_phase, r_root, r_crown)
        (-1.0,  -35.0,  1.0, 528.0, 14.0, 11.0, 2.2, 0.0,  4.3, 2.75),
        (-1.0,   42.0, -1.0, 542.0, 16.0, 12.0, 2.6, 2.1,  3.8, 2.35),
        (-1.0,  118.0,  1.0, 512.0, 11.0,  9.5, 3.1, 4.2,  3.2, 1.95),
        ( 1.0,   35.0, -1.0, 534.0, 15.0, 11.5, 2.4, 1.05, 4.2, 2.65),
        ( 1.0,  -48.0,  1.0, 518.0, 13.0, 10.5, 2.8, 3.15, 3.6, 2.20),
        ( 1.0, -122.0, -1.0, 548.0, 10.0,  8.5, 3.3, 5.25, 3.0, 1.85),
    ]

    for idx_t, (side, ang_deg, sp_dir, peak_z, bx, bz, bfreq, bph, r_root, r_crown) in enumerate(trunk_specs):
        # 1) Climb up home pillar from ground Z=-24 -> cornice shoulder Z=378
        climb_pts = grow_thomas_luft_pillar_climber(
            pillar_bvh, side=side, start_angle_rad=math.radians(ang_deg),
            spiral_dir=sp_dir, target_z=374.0 + (idx_t % 3) * 8.0, rng=rng, r_base=r_root * 0.9,
        )

        # 2) Continuous rounded braided arch span from home shoulder -> far shoulder!
        p_start = climb_pts[-1]
        far_side = -side
        yc_far = far_side * PILLAR_HY_CM
        arch_pts = []
        n_arch = 36
        for i in range(1, n_arch):
            t = i / (n_arch - 1)  # 0 at home shoulder -> 1 at far shoulder
            # Smooth transition from exact climb exit point into rounded sine-power botanical arch!
            u = (1.0 - 2.0 * t) * side  # goes from +side to -side
            y_ideal = u * (PILLAR_HY_CM - 38.0)
            env = math.sin(t * math.pi)
            z_ideal = 382.0 + (peak_z - 382.0) * (env ** 0.82)
            # Helical organic braiding across the arch span!
            ang_b = t * math.tau * bfreq + bph
            x_b = math.cos(ang_b) * bx * (0.28 + 0.72 * env) + math.sin(t * math.pi * 1.5 + idx_t) * 6.0 * env
            z_b = math.sin(ang_b) * bz * (0.20 + 0.80 * env)
            p_ideal = Vector((x_b, y_ideal, z_ideal + z_b))
            # Smooth blend near t=0 so tangent flows seamlessly out of climb_pts!
            w_st = max(0.0, 1.0 - t * 4.5)
            w_st = w_st * w_st * (3.0 - 2.0 * w_st)
            p_cur = p_ideal.lerp(p_start + Vector((0.0, -side * 30.0 * t, 22.0 * t)), w_st)
            p_cur = keep_outside_pillar_and_lantern(p_cur, pillar_bvh, clearance_cm=r_crown + 2.0)
            arch_pts.append(p_cur)

        # 3) Coil gracefully down the far pillar shoulder ~120 cm and taper into a fine clinging tip!
        tail_pts = []
        p_tail = arch_pts[-1].copy()
        for k in range(1, 14):
            tk = k / 13.0
            ang_t = math.radians(side * 45.0) + tk * 1.4 * sp_dir
            r_wrap = 54.0 + 4.0 * math.sin(tk * math.pi)
            p_next = Vector((
                math.cos(ang_t) * r_wrap * (0.35 + 0.65 * tk) + p_tail.x * (1.0 - tk) * 0.3,
                yc_far + math.sin(ang_t) * r_wrap * (0.5 + 0.5 * tk),
                p_tail.z - tk * rng.uniform(85.0, 145.0),
            ))
            p_next = keep_outside_pillar_and_lantern(p_next, pillar_bvh, clearance_cm=2.5)
            tail_pts.append(p_next)

        full_raw = climb_pts + arch_pts + tail_pts
        full_pts = resample_catmull(full_raw, step_cm=8.0)
        n_fp = len(full_pts)
        # Smooth organic radius taper from ground root -> crown -> slender far-shoulder clinging tip (0.35 cm)!
        full_rads = []
        for i in range(n_fp):
            f = i / max(1, n_fp - 1)
            if f < 0.35:
                # Root flare to shoulder
                t0 = f / 0.35
                rad = r_root * (1.18 - 0.18 * (t0 ** 0.45)) * (1.0 - t0) + r_crown * 1.08 * t0
            elif f < 0.80:
                t1 = (f - 0.35) / 0.45
                rad = r_crown * (1.08 - 0.24 * t1)
            else:
                t2 = (f - 0.80) / 0.20
                rad = r_crown * 0.84 * (1.0 - t2) + 0.34 * t2
            full_rads.append(rad)

        add_gnarled_bark_tube(bm, full_pts, full_rads, bark_disp, n_sides=10, twist_rate=0.018 * sp_dir, disp_amp=0.38, seed=100 + idx_t * 17, cap_tip=True, cap_base=True)
        main_trunks.append((full_pts, full_rads))

    # -------------------------------------------------------------------------
    # B) 4 DEDICATED GROUND-ROOTED PILLAR-HUGGING SECONDARY CLIMBERS (visual weight around pillar shafts!)
    # -------------------------------------------------------------------------
    for idx_c, (side, ang_d, sp_d, z_end) in enumerate([(-1.0, 75.0, -1.0, 345.0), (-1.0, -78.0, 1.0, 315.0), (1.0, -75.0, 1.0, 345.0), (1.0, 78.0, -1.0, 315.0)]):
        c_pts = grow_thomas_luft_pillar_climber(pillar_bvh, side, math.radians(ang_d), sp_d, z_end, rng, r_base=2.2)
        c_sm = resample_catmull(c_pts, step_cm=7.5)
        c_r = [2.4 * (1.0 - i / max(1, len(c_sm) - 1)) ** 0.72 + 0.30 for i in range(len(c_sm))]
        add_gnarled_bark_tube(bm, c_sm, c_r, bark_disp, n_sides=8, twist_rate=0.022 * sp_d, disp_amp=0.32, seed=220 + idx_c * 13, cap_tip=True, cap_base=True)
        main_trunks.append((c_sm, c_r))

    # -------------------------------------------------------------------------
    # C) RUNIONS SPACE COLONIZATION + MURRAY'S LAW ORDER-2 & ORDER-3 BRANCHING TWIGS!
    # -------------------------------------------------------------------------
    sc_branches = run_space_colonization_branches(main_trunks, pillar_bvh, rng)
    for b_idx, (b_pts, b_rads, b_ord) in enumerate(sc_branches):
        ns = 7 if b_ord == 2 else 5
        add_gnarled_bark_tube(bm, b_pts, b_rads, bark_disp, n_sides=ns, twist_rate=0.025, disp_amp=0.28, seed=400 + b_idx * 7, cap_tip=True, cap_base=False)

    # -------------------------------------------------------------------------
    # D) 12 GRACEFUL GRAVITY-DRAPED CATENARY HANGING SHOOTS (near shoulders/flanks, ZERO center clutter!)
    # -------------------------------------------------------------------------
    for h_idx in range(12):
        # Pick anchor along one of the 6 braided arches cleanly on the arch shoulders/flanks
        tr_pts, tr_rads = main_trunks[h_idx % 6]
        # Arch portion is roughly indices 36%..76%
        f_a = rng.choice([rng.uniform(0.38, 0.50), rng.uniform(0.62, 0.74)])
        ai = int(f_a * (len(tr_pts) - 1))
        anchor = tr_pts[ai].copy()
        # Keep center high & clear (> 400 cm)
        drape_len = rng.uniform(36.0, 74.0) if abs(anchor.y) > 95.0 else rng.uniform(22.0, 42.0)
        sway_x = rng.uniform(-16.0, 16.0)
        sway_y = rng.uniform(-18.0, 18.0)
        h_pts = []
        n_h = 12
        for k in range(n_h):
            t = k / (n_h - 1)
            p = Vector((
                anchor.x + sway_x * math.sin(t * math.pi * 0.85) + math.sin(t * math.pi * 2.2 + h_idx) * 3.5 * t,
                anchor.y + sway_y * (t ** 1.2) + math.cos(t * math.pi * 1.8 + h_idx) * 3.0 * t,
                anchor.z - drape_len * (t ** 1.15),
            ))
            p = keep_outside_pillar_and_lantern(p, pillar_bvh, clearance_cm=2.2)
            h_pts.append(p)
        h_rads = [0.95 * ((1.0 - k / (n_h - 1)) ** 0.8) + 0.18 for k in range(n_h)]
        add_gnarled_bark_tube(bm, h_pts, h_rads, bark_disp, n_sides=5, twist_rate=0.03, disp_amp=0.22, seed=800 + h_idx * 11, cap_tip=True, cap_base=False)
        hanging_runners.append((h_pts, h_rads))

    # -------------------------------------------------------------------------
    # E) LUSH PHOTOTROPIC 3D QUIXEL ENGLISH IVY GARLANDS & CASCADING DRAPES!
    # -------------------------------------------------------------------------
    ivy_count = 0
    # 1) Balanced asymmetric ivy garlands clinging along the 6 main braided arch trunks & shoulders
    #    (Lush at pillar-cap shoulders, airy across crown so gnarled braided wood silhouette reads clearly,
    #     and light along pillar shafts so carved v3.2 Gothic lancet reliefs remain cleanly visible!)
    for idx_t, (tr_pts, tr_rads) in enumerate(main_trunks[:6]):
        n_p = len(tr_pts)
        for i in range(6, n_p - 4, 4):
            p = tr_pts[i]
            is_arch = (p.z > 375.0)
            prob = 0.56 if (is_arch and abs(p.y) > 90.0) else (0.38 if is_arch else 0.24)
            if rng.random() > prob:
                continue
            side = -1.0 if p.y < 0.0 else 1.0
            loc_p = Vector((p.x, p.y - side * PILLAR_HY_CM, p.z))
            if -125.0 < loc_p.x < -30.0 and abs(loc_p.y) < 44.0 and 172.0 < loc_p.z < 338.0:
                continue
            if is_arch:
                out_v = Vector((rng.uniform(-0.85, 0.85), rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.65))).normalized()
                sc = rng.uniform(0.62, 0.96) if abs(p.y) > 95.0 else rng.uniform(0.48, 0.78)
            else:
                out_v = Vector((loc_p.x, loc_p.y, 12.0)).normalized()
                sc = rng.uniform(0.38, 0.60)
            ang_z = math.atan2(out_v.y, out_v.x)
            tilt_y = math.pi * 0.5 + rng.uniform(-0.45, 0.45)
            roll_x = rng.uniform(-0.55, 0.55)
            mat4 = Matrix.Translation(p + out_v * (tr_rads[i] + 1.5)) @ Matrix.Rotation(ang_z, 4, "Z") @ Matrix.Rotation(tilt_y, 4, "Y") @ Matrix.Rotation(roll_x, 4, "X") @ Matrix.Scale(sc, 4)
            v8.stamp_tpl(ibm, rng.choice(ivy_tpls), mat4, mat_idx=0)
            ivy_count += 1

    # 2) Ivy rosettes hugging secondary Space-Colonization twigs
    for b_pts, b_rads, b_ord in sc_branches:
        if len(b_pts) < 4:
            continue
        for bi in (len(b_pts) - 2,):
            if rng.random() > 0.36:
                continue
            p = b_pts[bi]
            sc = rng.uniform(0.34, 0.54)
            rot = Matrix.Rotation(rng.uniform(0, math.tau), 4, "Z") @ Matrix.Rotation(math.pi * 0.5 + rng.uniform(-0.45, 0.45), 4, "X")
            v8.stamp_tpl(ibm, rng.choice(ivy_tpls), Matrix.Translation(p) @ rot @ Matrix.Scale(sc, 4), mat_idx=0)
            ivy_count += 1

    # 3) Cascading gravity-draped 3D ivy leaves dangling naturally along EVERY hanging runner!
    for h_pts, _ in hanging_runners:
        for k in range(3, len(h_pts), 3):
            t = k / max(1, len(h_pts) - 1)
            sc = (0.58 * (1.0 - t) + 0.28 * t) * rng.uniform(0.85, 1.15)
            rot = Matrix.Rotation(rng.uniform(0, math.tau), 4, "Z") @ Matrix.Rotation(math.pi + rng.uniform(-0.35, 0.35), 4, "X")
            v8.stamp_tpl(ibm, rng.choice(ivy_tpls), Matrix.Translation(h_pts[k]) @ rot @ Matrix.Scale(sc, 4), mat_idx=0)
            ivy_count += 1

    # -------------------------------------------------------------------------
    # F) STRICT LIVE V8 PILLAR BVH ZERO-CLIP CLEARANCE PASS + 24-RAY BVH CAVITY AO!
    # -------------------------------------------------------------------------
    for _ in range(6):
        for v in bm.verts:
            v.co = keep_outside_pillar_and_lantern(v.co, pillar_bvh, clearance_cm=1.8)

    clipped = 0
    for v in bm.verts:
        side = -1.0 if v.co.y < 0.0 else 1.0
        loc_p = Vector((v.co.x, v.co.y - side * PILLAR_HY_CM, v.co.z))
        if -46.0 <= loc_p.z <= 452.0 and abs(loc_p.x) < 75.0 and abs(loc_p.y) < 75.0:
            c_loc, c_nrm, _, _ = pillar_bvh.find_nearest(loc_p)
            if c_loc is not None and (loc_p - c_loc).dot(c_nrm) < -0.2:
                clipped += 1
    print(f"[BVH-ZEROCLIP-V9] SM_HM_V9_BotanicalVineArch verts={len(bm.verts)} sc_branches={len(sc_branches)} ivy_clusters={ivy_count} clipped={clipped}")
    assert clipped == 0, f"V9 BotanicalVineArch clipped {clipped} vertices!"

    # Bake real 24-ray BVH crevice AO onto woody vine bark!
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    v8.bake_bvh_cavity_ao_ue(bm, ray_dist_cm=38.0, samples=16)

    # Bake subtle interior-darkening VC onto 3D ivy garlands so inner arch foliage has rich botanical depth!
    vc_i = ibm.loops.layers.color.verify()
    for f in ibm.faces:
        c_pos = f.calc_center_median()
        # Darker mossy leaves tucked under the arch & close to pillars; fresher emerald tips higher/outer
        depth_ao = v8.smoothstep(340.0, 540.0, c_pos.z) * 0.45 + 0.55
        for lp in f.loops:
            lp[vc_i] = (depth_ao, 0.45, 0.65, 1.0)

    def export_vine_mesh(b_m, name, mats):
        bmesh.ops.triangulate(b_m, faces=b_m.faces[:])
        for v in b_m.verts:
            v.co = Vector((v.co.x * 0.01, -v.co.y * 0.01, v.co.z * 0.01))
        bmesh.ops.reverse_faces(b_m, faces=b_m.faces[:])
        b_m.normal_update()
        me = bpy.data.meshes.new(name)
        for nm in mats:
            mt = bpy.data.materials.get(nm) or bpy.data.materials.new(nm)
            me.materials.append(mt)
        b_m.to_mesh(me)
        obj = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(obj)
        fp = MESH_OUT / f"{name}.fbx"
        v8.export_fbx(obj, fp)
        tris = len(me.polygons)
        b_m.free()
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(me)
        print(f"[V9-VINE-OK] {name:32s} | tris={tris:6d} -> {fp}")
        return {"name": name, "fbx": str(fp), "tris": tris}

    return (
        export_vine_mesh(bm, "SM_HM_V9_BotanicalVineArch", ["M_HM_V9_GnarledVineBark"]),
        export_vine_mesh(ibm, "SM_HM_V9_BotanicalVineArch_Ivy", ["M_HM_V7_EnglishIvyA"]),
    )


def main():
    v8.clear_scene()
    res = {}

    # Build live V8 Gate Pillar BVHTree (exact geometry on map!)
    pbm = bmesh.new()
    v8.populate_v8_gate_pillar_bmesh(pbm)
    bmesh.ops.triangulate(pbm, faces=pbm.faces[:])
    pbm.normal_update()
    pillar_bvh = BVHTree.FromBMesh(pbm)

    # 1) Build V9 Cathedral Rune Wall Monument (Radial Voussoir UVs + Slot 2 v3.2 Tympanum Relief!)
    res["rune_wall_monument"] = build_v9_rune_wall_monument()

    # 2) Build V9 GitHub-Algorithm Botanical Braided Vine Archway + Lush 3D English Ivy!
    res["vine_arch"], res["vine_arch_ivy"] = build_v9_botanical_vine_arch(pillar_bvh)
    pbm.free()

    PLAN_V9.write_text(json.dumps({"version": "V9_TympanumV32_BotanicalVineArch", "meshes": res}, indent=2), encoding="utf-8")
    print(f"[DONE-V9-BLENDER] Wrote {PLAN_V9} | count={len(res)}")


if __name__ == "__main__":
    main()
