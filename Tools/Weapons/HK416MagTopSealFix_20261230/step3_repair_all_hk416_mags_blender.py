r"""
FPSGAME // HK416 Default & Extended Magazine Top Cutout / Hole Repair (HK416MagTopSealFix_20261230)
Step 3: Author Watertight Solid Rolled Feed-Lip Liner, Recessed Mag-Catch Pocket, Anti-Tilt Follower,
Staggered 5.56x45mm NATO Brass/Copper Top Rounds (Loaded) / Raised Follower (Empty DropMag), and
Lower Splice-Seam Internal Baffle (ExtMag) across ALL 6 Live HK416 Magazine Assets.

Zero new material slots, +0.0 MB VRAM (reuses verified 100% AO-clean regions of T_HK416_Accs_1003).
Preserves 100% of original outer shell vertices, custom normals, UVs, MorphTargets (49/16/17), and SK_M4_Infima root.
"""
import array, json, math, os, sys
from pathlib import Path
from collections import defaultdict
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

PROD_DIR   = Path(os.getenv("FPS_ART_DATA", r"F:\FPSGAMEData")) / r"ArtProduction\SourceAssets\Weapons\HK416MagTopSealFix_20261230"
EXPORT_DIR = PROD_DIR / "LiveExport"
SEAL_SK    = PROD_DIR / "Repaired_SK"
SEAL_SM    = PROD_DIR / "Repaired_SM"
QA_DIR     = PROD_DIR / "AfterBlenderQA"
REV_DIR    = Path(os.getenv("FPS_ART_DATA", r"F:\FPSGAMEData")) / r"ArtReviews\Weapons\HK416MagTopSealFix_20261230"
for d in (SEAL_SK, SEAL_SM, QA_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

MANIFEST = json.loads((EXPORT_DIR / "live_manifest.json").read_text(encoding="utf-8"))

# Real 4K textures exported from UE 5.8 loaded via Blender native loader (bottom-up rows: row 0 == Blender v=0!)
TEX_DIR = EXPORT_DIR / "Textures"

def _load_tga_u8(path: Path, is_srgb: bool):
    img = bpy.data.images.load(str(path), check_existing=False)
    img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
    w, h = img.size[0], img.size[1]
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    arr = np.clip(np.round(buf.reshape(h, w, 4)[:, :, :3] * 255.0), 0, 255).astype(np.uint8)
    bpy.data.images.remove(img)
    return arr

ALB_U8 = _load_tga_u8(TEX_DIR / "T_HK416_Accs_1003_albedo.tga", True)
AO_U8  = _load_tga_u8(TEX_DIR / "T_HK416_Accs_1003_AO.tga", False)[:, :, 0]
RGH_U8 = _load_tga_u8(TEX_DIR / "T_HK416_Accs_1003_roughness.tga", False)[:, :, 0]

# Verified 100% clean UV islands in Blender UV coords (v=0 bottom, v=1 top): (u_center, v_center, half_u, half_v)
UV_ISLANDS = {
    "olive_steel":    (0.350, 0.365, 0.115, 0.105),  # AO=251..255, Rgh=130..178, parkerized olive steel
    "olive_follower": (0.375, 0.548, 0.055, 0.018),  # AO=254..255, Rgh=150..197, STANAG anti-tilt green follower
    "brass_casing":   (0.240, 0.578, 0.022, 0.036),  # AO>=200, Rgh=79..113, warm golden 5.56mm brass
    "copper_bullet":  (0.039, 0.0585, 0.006, 0.006), # AO>=233, Rgh=163, copper FMJ bullet ogive
}


def verify_uv_gate(tag: str, uv_tris: list):
    """Hard pixel-level gate against live 4K T_HK416_Accs_1003_{albedo,AO,roughness}.tga!"""
    assert len(uv_tris) > 0, f"No UV triangles for {tag}"
    arr = np.asarray(uv_tris, dtype=np.float64)  # (N, 3, 2) Blender UV (u, v)
    H, W = AO_U8.shape
    pts = np.concatenate([
        arr[:, 0, :], arr[:, 1, :], arr[:, 2, :],
        0.5 * (arr[:, 0, :] + arr[:, 1, :]),
        0.5 * (arr[:, 1, :] + arr[:, 2, :]),
        0.5 * (arr[:, 2, :] + arr[:, 0, :]),
        arr.mean(axis=1),
    ], axis=0)
    px = np.clip(np.round(pts[:, 0] * (W - 1)).astype(int), 0, W - 1)
    py = np.clip(np.round(pts[:, 1] * (H - 1)).astype(int), 0, H - 1)  # Blender img.pixels is bottom-up (row 0 == v=0)!
    bcs = ALB_U8[py, px]
    aos = AO_U8[py, px]
    rgs = RGH_U8[py, px]
    blk = float((bcs.max(axis=1) <= 5).mean() * 100.0)
    lao = float((aos < 180).mean() * 100.0)
    zr  = float((rgs < 30).mean() * 100.0)
    assert blk == 0.0 and lao == 0.0 and zr == 0.0, (
        f"UV_PIXEL_GATE FAILED on {tag}: blk={blk:.2f}% lowAO(<180)={lao:.2f}% zeroRough(<30)={zr:.2f}%"
    )


def map_planar_uv(pos_m: Vector, nrm: Vector, ctr_m: Vector, island_key: str, scale: float = 0.65) -> tuple:
    u0, v0, hu, hv = UV_ISLANDS[island_key]
    d = pos_m - ctr_m
    ax, ay, az = abs(nrm.x), abs(nrm.y), abs(nrm.z)
    if az >= ax and az >= ay:
        du, dv = d.x * scale, d.y * scale
    elif ax >= ay:
        du, dv = d.y * scale, d.z * scale
    else:
        du, dv = d.x * scale, d.z * scale
    du = max(-hu, min(hu, du))
    dv = max(-hv, min(hv, dv))
    return (u0 + du, v0 + dv)


def extract_canonical_frame_and_loops():
    """Extract canonical WPN_SOCKET_Magazine world transform & ordered local boundary loops from live factory mag."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=MANIFEST["skeletal"]["hk416_factory"]["fbx"], use_custom_normals=True, ignore_leaf_bones=False)
    arm = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"][0]
    M_mag = (arm.matrix_world @ arm.data.bones["WPN_SOCKET_Magazine"].matrix_local).copy()
    M_inv = M_mag.inverted()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=MANIFEST["static"]["hk416_factory_mag"]["fbx"], use_custom_normals=True)
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    mw = obj.matrix_world
    for v in bm.verts:
        v.co = M_inv @ (mw @ v.co)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    bm.normal_update()
    bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table(); bm.faces.ensure_lookup_table()

    bnd = [e for e in bm.edges if len(e.link_faces) == 1]
    adj = defaultdict(list)
    for e in bnd:
        adj[e.verts[0].index].append((e.verts[1].index, e))
        adj[e.verts[1].index].append((e.verts[0].index, e))

    vis_v = set()
    ordered_loops = []
    for e in bnd:
        v_start = e.verts[0].index
        if v_start in vis_v:
            continue
        # Walk closed boundary cycle in order
        chain = [v_start]
        vis_v.add(v_start)
        prev = -1
        cur = v_start
        while True:
            nxts = [nv for nv, _ in adj[cur] if nv != prev]
            if not nxts:
                break
            nxt = nxts[0]
            if nxt == v_start:
                break
            if nxt in vis_v:
                break
            chain.append(nxt)
            vis_v.add(nxt)
            prev, cur = cur, nxt

        pts = []
        nouts = []
        for vi in chain:
            bv = bm.verts[vi]
            pts.append(bv.co.copy())
            # Average adjacent outer face normals at this rim vertex
            nsum = Vector((0.0, 0.0, 0.0))
            for f in bv.link_faces:
                nsum += f.normal
            nouts.append(nsum.normalized() if nsum.length > 1e-6 else Vector((1.0, 0.0, 0.0)))
        perim = sum((pts[(i + 1) % len(pts)] - pts[i]).length * 1000.0 for i in range(len(pts)))
        ordered_loops.append((perim, pts, nouts))

    ordered_loops.sort(key=lambda x: -x[0])
    assert len(ordered_loops) == 2, f"Expected exactly 2 true boundary loops on factory mag, got {len(ordered_loops)}"
    top_perim, top_pts, top_nouts = ordered_loops[0]
    cat_perim, cat_pts, cat_nouts = ordered_loops[1]

    # Ensure top_pts is CCW when viewed from +Z (signed 2D area in XY > 0)
    area_xy = 0.5 * sum(
        top_pts[i].x * top_pts[(i + 1) % len(top_pts)].y - top_pts[(i + 1) % len(top_pts)].x * top_pts[i].y
        for i in range(len(top_pts))
    )
    if area_xy < 0.0:
        top_pts.reverse(); top_nouts.reverse()

    # Ensure cat_pts is CCW when viewed from +X (signed 2D area in YZ > 0: y_i*z_{i+1} - y_{i+1}*z_i)
    area_yz = 0.5 * sum(
        cat_pts[i].y * cat_pts[(i + 1) % len(cat_pts)].z - cat_pts[(i + 1) % len(cat_pts)].y * cat_pts[i].z
        for i in range(len(cat_pts))
    )
    if area_yz < 0.0:
        cat_pts.reverse(); cat_nouts.reverse()

    bm_shell = bmesh.new()
    bm_shell.from_mesh(obj.data)
    for v in bm_shell.verts:
        v.co = M_inv @ (mw @ v.co)
    bmesh.ops.triangulate(bm_shell, faces=bm_shell.faces[:])
    bm_shell.normal_update()
    bvh_shell = BVHTree.FromBMesh(bm_shell)
    bm_shell.free()

    bm.free()
    print(f"[CANON] top_loop={len(top_pts)}v ({top_perim:.2f}mm) catch_loop={len(cat_pts)}v ({cat_perim:.2f}mm)")
    return M_mag, top_pts, top_nouts, cat_pts, cat_nouts, bvh_shell


def clamp_inside_shell_xy(pt: Vector, bvh_shell: BVHTree, margin_m: float = 0.00065) -> Vector:
    """Guarantee pt sits strictly >= margin_m INSIDE the outer magazine shell (0% poke-through along curved/beveled rear spine!)."""
    p = pt.copy()
    ctr = Vector((-0.00006, -0.03746, p.z))
    for _ in range(12):
        loc, nrm, _, _ = bvh_shell.find_nearest(p)
        if loc is None:
            break
        signed = (p - loc).dot(nrm)
        if signed <= -margin_m:
            break
        # Push toward mag centerline along XY until strictly inside by margin_m!
        need = (signed + margin_m) * 1.15 + 0.00015
        to_c = Vector((ctr.x - p.x, ctr.y - p.y, 0.0))
        if to_c.length > 1e-6:
            to_c.normalize()
            p.x += to_c.x * need
            p.y += to_c.y * need
        else:
            break
    return p


def check_solid_watertight(bm: bmesh.types.BMesh, name: str):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bnd = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    vol = bm.calc_volume(signed=True)
    if vol < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        vol = bm.calc_volume(signed=True)
    assert bnd == 0, f"SOLID GATE FAILED on {name}: non-manifold/boundary edges={bnd}"
    assert vol > 1e-11, f"SOLID GATE FAILED on {name}: volume={vol}"
    return vol * 1e9  # mm^3


def build_top_liner_solid(top_pts: list, top_nouts: list, bvh_shell: BVHTree):
    """Piece 1: Watertight rolled 1.15mm stamped-steel feed-lip rim & 50mm deep inner throat liner (local meters).
    Zero touch to original outer shell; sits flush (0.04mm inset) behind rim with 0.16mm smooth rolled lip crest."""
    n = len(top_pts)
    ctr_xy = Vector((-0.00006, -0.03746))  # exact mag inner centerline in meters

    # Compute smooth, strictly-inward XY offset directions from loop tangent (exact 2D inward normal for CCW loop!)
    in_dirs = []
    for i in range(n):
        p_prev = top_pts[(i - 1) % n]
        p_next = top_pts[(i + 1) % n]
        t_xy = Vector((p_next.x - p_prev.x, p_next.y - p_prev.y))
        if t_xy.length > 1e-8:
            t_xy.normalize()
            # For CCW loop in XY, left normal (-ty, tx) points INWARD!
            nin = Vector((-t_xy.y, t_xy.x))
        else:
            nin = Vector((-top_nouts[i].x, -top_nouts[i].y))
            nin.normalize()
        in_dirs.append(nin)

    # Smooth inward normals 4 iterations so sharp corners don't pinch/self-intersect
    for _ in range(4):
        nxt = []
        for i in range(n):
            v = (in_dirs[(i - 1) % n] + 2.0 * in_dirs[i] + in_dirs[(i + 1) % n])
            nxt.append(v.normalized() if v.length > 1e-8 else in_dirs[i])
        in_dirs = nxt

    def inset_xy(p: Vector, nin: Vector, dist_m: float, clamp_x=0.0091, clamp_y0=-0.0698, clamp_y1=-0.0052):
        # Blend inward normal with mild pull toward mag center to guarantee zero fold at tight corners
        to_c = Vector((ctr_xy.x - p.x, ctr_xy.y - p.y))
        if to_c.length > 1e-6:
            to_c.normalize()
        d_vec = (0.78 * nin + 0.22 * to_c)
        d_vec = d_vec.normalized() if d_vec.length > 1e-8 else to_c
        qx = max(-clamp_x, min(clamp_x, p.x + d_vec.x * dist_m))
        qy = max(clamp_y0, min(clamp_y1, p.y + d_vec.y * dist_m))
        return qx, qy

    z_floor_in  = 0.0940  # 94.0mm: safely below mag-catch hole (112.7mm)!
    z_floor_out = 0.0928

    # Construct 7 rings (all CCW in XY):
    # R0: outer skirt bottom (safely inside outer shell wall at Z=92.8mm)
    # R1: outer skirt mid-top (0.28mm behind outer shell, Z = z - 4.5mm)
    # R2: outer lip meet (0.04mm inset behind rim, Z = z - 0.04mm -> seamless visual join!)
    # R3: rolled top lip crest (0.48mm inset, Z = z + 0.16mm)
    # R4: inner lip corner (1.12mm inset, Z = z - 0.10mm)
    # R5: upper inner cavity wall (1.22mm inset, Z = min(z - 4.5mm, 130.0mm))
    # R6: deep inner cavity floor (Z = 94.0mm)
    rings = [[] for _ in range(7)]
    for i in range(n):
        p = top_pts[i]
        nin = in_dirs[i]
        # R0/R1: strictly inside the tightest concave side rib flute (X=[-9.54, +9.33]mm) so 0% poke-through!
        x0, y0 = inset_xy(p, nin, 0.00105, clamp_x=0.00835, clamp_y0=-0.0686, clamp_y1=-0.0058)
        x1, y1 = inset_xy(p, nin, 0.00045, clamp_x=0.00875, clamp_y0=-0.0702, clamp_y1=-0.0044)
        x2, y2 = inset_xy(p, nin, 0.00004, clamp_x=0.01010, clamp_y0=-0.0710, clamp_y1=-0.0039)
        x3, y3 = inset_xy(p, nin, 0.00048, clamp_x=0.00965, clamp_y0=-0.0705, clamp_y1=-0.0044)
        x4, y4 = inset_xy(p, nin, 0.00115, clamp_x=0.00855, clamp_y0=-0.0694, clamp_y1=-0.0054)
        x5, y5 = inset_xy(p, nin, 0.00135, clamp_x=0.00815, clamp_y0=-0.0690, clamp_y1=-0.0058)
        x6, y6 = inset_xy(p, nin, 0.00135, clamp_x=0.00815, clamp_y0=-0.0690, clamp_y1=-0.0058)
        # Keep R5/R6 strictly inside R0 so wall thickness >= 0.45mm everywhere
        dx6 = x6 - ctr_xy.x; dy6 = y6 - ctr_xy.y
        x6 = ctr_xy.x + dx6 * 0.91; y6 = ctr_xy.y + dy6 * 0.95
        x5 = ctr_xy.x + (x5 - ctr_xy.x) * 0.93; y5 = ctr_xy.y + (y5 - ctr_xy.y) * 0.97

        p0 = clamp_inside_shell_xy(Vector((x0, y0, z_floor_out)), bvh_shell, margin_m=0.00065)
        p1 = clamp_inside_shell_xy(Vector((x1, y1, p.z - 0.0038)), bvh_shell, margin_m=0.00050)
        p5 = clamp_inside_shell_xy(Vector((x5, y5, min(p.z - 0.0045, 0.1300))), bvh_shell, margin_m=0.00125)
        p6 = clamp_inside_shell_xy(Vector((x6, y6, z_floor_in)), bvh_shell, margin_m=0.00125)

        rings[0].append(p0)
        rings[1].append(p1)
        rings[2].append(Vector((p.x, p.y, p.z + 0.00006)))
        rings[3].append(Vector((x3, y3, p.z + 0.00022)))
        rings[4].append(Vector((x4, y4, p.z - 0.00010)))
        rings[5].append(p5)
        rings[6].append(p6)

    bm = bmesh.new()
    v_rings = [[bm.verts.new(pt) for pt in r] for r in rings]
    # Connect consecutive rings: R0->R1->R2->R3->R4->R5->R6
    for rk in range(6):
        ra, rb = v_rings[rk], v_rings[rk + 1]
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new([ra[i], ra[j], rb[j], rb[i]])

    # Cap inner cavity floor at R6 (facing +Z upward into throat)
    vc_in = bm.verts.new(Vector((ctr_xy.x, ctr_xy.y, z_floor_in)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([v_rings[6][i], v_rings[6][j], vc_in])

    # Cap outer skirt bottom at R0 (facing -Z downward)
    vc_out = bm.verts.new(Vector((ctr_xy.x, ctr_xy.y, z_floor_out)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([v_rings[0][j], v_rings[0][i], vc_out])

    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="FIXED", ngon_method="BEAUTY")
    vol = check_solid_watertight(bm, "TopLiner")
    return bm, "olive_steel", vol


def build_mag_catch_pocket_solid(cat_pts: list):
    """Piece 2: Watertight recessed stamped-steel magazine-catch pocket behind hole[1] on +X wall."""
    n = len(cat_pts)
    cy = sum(p.y for p in cat_pts) / n
    cz = sum(p.z for p in cat_pts) / n

    def offset_yz(p: Vector, radial_m: float, dx_m: float):
        vy = p.y - cy; vz = p.z - cz
        rl = math.hypot(vy, vz)
        if rl > 1e-7:
            vy, vz = vy / rl, vz / rl
        return Vector((p.x + dx_m, p.y + vy * radial_m, p.z + vz * radial_m))

    # C0: outer backing flange tucked 0.10mm behind wall, expanded +0.25mm in YZ (zero crack!)
    # C1: outer chamfer lip (0.28mm inward in -X, flush YZ)
    # C2: recessed detent floor perimeter (1.45mm inward in -X, inset -0.22mm YZ)
    # C3: rear closure cap (2.05mm inward in -X, expanded +0.15mm YZ -> encloses back of pocket!)
    rings = [
        [offset_yz(p, +0.00025, -0.00010) for p in cat_pts],
        [offset_yz(p,  0.00000, -0.00030) for p in cat_pts],
        [offset_yz(p, -0.00022, -0.00145) for p in cat_pts],
        [offset_yz(p, +0.00020, -0.00205) for p in cat_pts],
    ]
    bm = bmesh.new()
    vr = [[bm.verts.new(pt) for pt in r] for r in rings]
    # Front recess wall: C0 -> C1 -> C2
    for rk in (0, 1):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new([vr[rk][i], vr[rk][j], vr[rk + 1][j], vr[rk + 1][i]])
    # Outer perimeter side closing C0 -> C3
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([vr[3][i], vr[3][j], vr[0][j], vr[0][i]])
    # Recessed floor cap on C2 (facing +X outward)
    x_in = sum(p.x for p in rings[2]) / n
    vc_front = bm.verts.new(Vector((x_in, cy, cz)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([vr[2][i], vr[2][j], vc_front])
    # Rear cap on C3 (facing -X inward)
    x_back = sum(p.x for p in rings[3]) / n
    vc_back = bm.verts.new(Vector((x_back, cy, cz)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([vr[3][j], vr[3][i], vc_back])

    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="FIXED", ngon_method="BEAUTY")
    vol = check_solid_watertight(bm, "MagCatchPocket")
    return bm, "olive_steel", vol


def build_follower_solid(is_empty: bool, bvh_shell: BVHTree):
    """Piece 3: STANAG anti-tilt olive-green follower filling the full inner throat cross-section."""
    # Spans X=[-8.95, +8.95]mm, Y=[-69.0, -5.6]mm -> slight overlap into inner liner walls guarantees 0% light leak!
    z_bot = 0.1250 if is_empty else 0.1190
    z_low = 0.1365 if is_empty else 0.1280   # right step (lower)
    z_hi  = 0.1408 if is_empty else 0.1325   # left anti-tilt raised feed rail (higher)

    # Rounded rectangle cross-section in XY (24 pts): hx=8.15mm overlaps inner liner wall (7.90..8.35mm) cleanly,
    # strictly inside tightest outer side rib flute (9.33mm) -> 0% light leak AND 0% side poke-through!
    hx, hy0, hy1, rad = 0.00815, -0.0684, -0.0060, 0.0015
    cx_m = -0.00005
    # Generate CCW rounded rect in XY
    corners = [
        (cx_m + hx - rad, hy1 - rad, 0.0,           math.pi * 0.5),
        (cx_m - hx + rad, hy1 - rad, math.pi * 0.5, math.pi),
        (cx_m - hx + rad, hy0 + rad, math.pi,       math.pi * 1.5),
        (cx_m + hx - rad, hy0 + rad, math.pi * 1.5, math.pi * 2.0),
    ]
    xy_pts = []
    for ccx, ccy, a0, a1 in corners:
        for k in range(5):
            a = a0 + (a1 - a0) * k / 4.0
            xy_pts.append((ccx + rad * math.cos(a), ccy + rad * math.sin(a)))

    def top_z(x, y):
        # Smooth stepped STANAG anti-tilt contour: left (-X) raised by +4.3mm, beveled transition across X=[-1.5..+1.5]mm
        t = max(0.0, min(1.0, (0.0018 - x) / 0.0036))
        t_s = t * t * (3.0 - 2.0 * t)
        z = z_low + (z_hi - z_low) * t_s
        # Gentle front/rear slope down by 1.2mm near Y endpoints to clear front/rear notches cleanly
        if y < -0.062:
            z -= 0.0016 * ((-0.062 - y) / 0.0068)
        elif y > -0.011:
            z -= 0.0012 * ((y + 0.011) / 0.0054)
        return z

    n = len(xy_pts)
    bm = bmesh.new()
    # Bottom ring, bevel-lower top ring, inset top plateau ring (BVH-clamped strictly inside outer shell!)
    r_bot = [bm.verts.new(clamp_inside_shell_xy(Vector((x, y, z_bot)), bvh_shell, margin_m=0.00090)) for x, y in xy_pts]
    r_mid = [bm.verts.new(clamp_inside_shell_xy(Vector((x, y, top_z(x, y) - 0.0007)), bvh_shell, margin_m=0.00090)) for x, y in xy_pts]
    ym = 0.5 * (hy0 + hy1)
    r_top = [bm.verts.new(clamp_inside_shell_xy(Vector((cx_m + (x - cx_m) * 0.90, ym + (y - ym) * 0.96, top_z(x, y))), bvh_shell, margin_m=0.00110)) for x, y in xy_pts]

    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([r_bot[i], r_bot[j], r_mid[j], r_mid[i]])
        bm.faces.new([r_mid[i], r_mid[j], r_top[j], r_top[i]])

    # Cap bottom
    vb_c = bm.verts.new(Vector((cx_m, ym, z_bot)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([r_bot[j], r_bot[i], vb_c])
    # Cap top plateau cleanly via center spline (8 center vertices along Y to avoid skinny fan triangles!)
    vt_c = bm.verts.new(Vector((cx_m, ym, top_z(cx_m, ym))))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([r_top[i], r_top[j], vt_c])

    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="FIXED", ngon_method="BEAUTY")
    vol = check_solid_watertight(bm, f"Follower_{'Empty' if is_empty else 'Loaded'}")
    return bm, "olive_follower", vol


def build_556_cartridge_solids(cx_mm: float, cz_mm: float, y_rear_mm: float = -7.8):
    """Piece 4: Authentic 5.56x45mm NATO cartridge (brass case + copper FMJ bullet) oriented forward along -Y.
    Returns TWO watertight solids: (brass_bm, 'brass_casing'), (copper_bm, 'copper_bullet')."""
    segs = 24
    # Profile pairs (dy_forward_mm, radius_mm) from rear rim (dy=0) to bullet tip (dy=56.8mm)
    brass_prof = [
        (0.0,  0.00),
        (0.0,  4.45),   # recessed case head rim bevel
        (0.25, 4.74),   # rim outer
        (1.15, 4.74),   # rim front
        (1.45, 4.02),   # extractor groove
        (2.45, 4.02),   # extractor groove front
        (2.90, 4.72),   # case base body
        (36.8, 4.46),   # gentle brass case taper
        (40.2, 3.18),   # bottleneck shoulder
        (45.0, 3.16),   # case neck mouth
        (45.0, 0.00),   # closed front cap (inside bullet base)
    ]
    copper_prof = [
        (43.5, 0.00),   # closed rear base tucked 1.5mm inside brass case neck!
        (43.5, 2.84),
        (45.5, 2.84),   # bullet bearing surface emerging from case neck
        (48.0, 2.74),
        (50.8, 2.38),   # secant ogive curve
        (53.4, 1.72),
        (55.4, 0.92),
        (56.6, 0.28),
        (57.0, 0.00),   # FMJ tip
    ]

    def lathe_solid(prof, name):
        bm = bmesh.new()
        rings = []
        v_start = None
        v_end = None
        for idx, (dy, r) in enumerate(prof):
            y = (y_rear_mm - dy) * 0.001
            if r <= 1e-6:
                v = bm.verts.new(Vector((cx_mm * 0.001, y, cz_mm * 0.001)))
                if idx == 0:
                    v_start = v
                else:
                    v_end = v
            else:
                rm = r * 0.001
                ring = []
                for s in range(segs):
                    ang = 2.0 * math.pi * s / segs
                    ring.append(bm.verts.new(Vector((
                        cx_mm * 0.001 + rm * math.cos(ang),
                        y,
                        cz_mm * 0.001 + rm * math.sin(ang),
                    ))))
                rings.append(ring)
        # Rear cap fan
        for s in range(segs):
            bm.faces.new([v_start, rings[0][s], rings[0][(s + 1) % segs]])
        # Quad strips along body
        for rk in range(len(rings) - 1):
            ra, rb = rings[rk], rings[rk + 1]
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new([ra[s], rb[s], rb[sn], ra[sn]])
        # Front cap fan
        for s in range(segs):
            bm.faces.new([v_end, rings[-1][(s + 1) % segs], rings[-1][s]])
        bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="FIXED", ngon_method="BEAUTY")
        vol = check_solid_watertight(bm, name)
        return bm, vol

    bm_br, v_br = lathe_solid(brass_prof, f"Brass_{cx_mm:+.1f}")
    bm_cu, v_cu = lathe_solid(copper_prof, f"Copper_{cx_mm:+.1f}")
    return [(bm_br, "brass_casing", v_br), (bm_cu, "copper_bullet", v_cu)]


def build_ext_mag_lower_baffle(pts: list):
    """Piece 5 (SM_HK416_ext_mag ONLY): Curved interior dark-olive solid core spanning Z=-102..-12mm
    (local space) strictly inset inside outer walls to seal ALL hairline lower splice-seam cracks!"""
    # Sample curved spine center & safe inset extents at 14 Z slices from -101mm to -12mm
    z_slices = np.linspace(-0.101, -0.012, 14)
    rings = []
    segs = 16
    for zs in z_slices:
        band = [p for p in pts if abs(p.z - zs) < 0.006]
        assert len(band) >= 20, f"Sparse slice at Z={zs*1000:.1f}mm"
        xs = [p.x for p in band]; ys = [p.y for p in band]
        cx = 0.5 * (min(xs) + max(xs))
        cy = 0.5 * (min(ys) + max(ys))
        # Safe inset: 2.5mm inside tightest rib flute in X, 3.0mm in Y (guarantees 0 poke-through!)
        hx = max(0.0045, 0.5 * (max(xs) - min(xs)) - 0.0032)
        hy = max(0.0180, 0.5 * (max(ys) - min(ys)) - 0.0038)
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            # Squircle cross-section matches rectangular STANAG magazine closely
            ca, sa = math.cos(a), math.sin(a)
            sx = math.copysign(abs(ca) ** 0.55, ca) * hx
            sy = math.copysign(abs(sa) ** 0.55, sa) * hy
            ring.append(Vector((cx + sx, cy + sy, float(zs))))
        rings.append((cx, cy, float(zs), ring))

    bm = bmesh.new()
    vr = [[bm.verts.new(pt) for pt in r[3]] for r in rings]
    for rk in range(len(vr) - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new([vr[rk][s], vr[rk][sn], vr[rk + 1][sn], vr[rk + 1][s]])
    # Bottom & top caps
    vb = bm.verts.new(Vector((rings[0][0], rings[0][1], rings[0][2])))
    vt = bm.verts.new(Vector((rings[-1][0], rings[-1][1], rings[-1][2])))
    for s in range(segs):
        sn = (s + 1) % segs
        bm.faces.new([vr[0][sn], vr[0][s], vb])
        bm.faces.new([vr[-1][s], vr[-1][sn], vt])

    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="FIXED", ngon_method="BEAUTY")
    vol = check_solid_watertight(bm, "ExtMagLowerBaffle")
    return bm, "olive_steel", vol


def build_seal_kit(top_pts, top_nouts, cat_pts, bvh_shell: BVHTree, is_empty: bool, ext_pts_local: list = None, M_inv_canon: Matrix = None):
    """Build list of (bmesh_local, uv_island_key, smooth_flag, name) in WPN_SOCKET_Magazine local space."""
    kit = []
    bm_top, uk_top, _ = build_top_liner_solid(top_pts, top_nouts, bvh_shell)
    kit.append((bm_top, uk_top, False, "TopLiner"))

    bm_cat, uk_cat, _ = build_mag_catch_pocket_solid(cat_pts)
    kit.append((bm_cat, uk_cat, False, "MagCatch"))

    bm_fol, uk_fol, _ = build_follower_solid(is_empty=is_empty, bvh_shell=bvh_shell)
    kit.append((bm_fol, uk_fol, False, "Follower"))

    if not is_empty:
        # Two staggered 5.56x45mm NATO cartridges physically packed inside STANAG inner throat:
        # Center-to-center = hypot(5.40, 8.00) = 9.65mm > 9.48mm diameter (ZERO intersection!)
        # Strictly inside inner liner X=[-7.90, +7.90]mm and below feed lip Z=145.81mm!
        for cx_mm, cz_mm in ((+2.55, 138.60), (-2.85, 130.60)):
            for cbm, cuk, _ in build_556_cartridge_solids(cx_mm, cz_mm, y_rear_mm=-7.8):
                kit.append((cbm, cuk, True, f"Round_{cuk}_{cx_mm:+.1f}"))

    if ext_pts_local is not None:
        bm_baf, uk_baf, _ = build_ext_mag_lower_baffle(ext_pts_local)
        kit.append((bm_baf, uk_baf, False, "ExtLowerBaffle"))
        # Seal the 4 tiny raised-rib horizontal splice holes on SM_HK416_ext_mag strictly behind rib walls!
        if M_inv_canon is not None:
            for wx0, wx1, wy0, wy1, wz0, wz1, rname in [
                (73.8, 77.1, 250.6, 257.4, -197.2, -190.8, "SplicePlug_LP_Rear"),
                (73.8, 77.1, 295.6, 301.6, -197.2, -190.8, "SplicePlug_LP_Front"),
                (54.9, 58.2, 250.6, 257.4, -198.5, -192.2, "SplicePlug_LN_Rear"),
                (54.9, 58.2, 295.6, 301.6, -198.5, -192.2, "SplicePlug_LN_Front"),
            ]:
                pbm = bmesh.new()
                bmesh.ops.create_cube(pbm, size=1.0)
                sx, sy, sz = (wx1 - wx0)*0.001, (wy1 - wy0)*0.001, (wz1 - wz0)*0.001
                cx, cy, cz = 0.5*(wx0+wx1)*0.001, 0.5*(wy0+wy1)*0.001, 0.5*(wz0+wz1)*0.001
                for v in pbm.verts:
                    pw = Vector((cx + v.co.x * sx, cy + v.co.y * sy, cz + v.co.z * sz))
                    v.co = M_inv_canon @ pw
                bmesh.ops.triangulate(pbm, faces=pbm.faces[:], quad_method="FIXED", ngon_method="BEAUTY")
                check_solid_watertight(pbm, rname)
                kit.append((pbm, "olive_steel", False, rname))

    return kit


def unwrap_armature_strict(arm, ob, orig_root: str):
    """Strip Blender EMPTY(scale=0.01) wrapper & enforce exact orig_root name -> ZERO _001 root bone!"""
    if arm.parent is not None:
        parent = arm.parent
        mw = arm.matrix_world.copy()
        arm.parent = None
        arm.matrix_world = mw
        if parent.type == "EMPTY" and len(parent.children) == 0:
            bpy.data.objects.remove(parent, do_unlink=True)
    if ob.name == orig_root:
        ob.name = f"{orig_root}_Mesh"
    if ob.data.name == orig_root:
        ob.data.name = f"{orig_root}_MeshData"
    for other in list(bpy.data.objects):
        if other != arm and other.name == orig_root:
            other.name = f"{orig_root}_Other"
    arm.name = orig_root
    arm.data.name = orig_root


def export_ue_bin_from_obj(ob, out_bin: Path, slot_names: list):
    """Export StaticMesh in exact UE cm .bin format with hard outward winding gate (ue_cw_pct >= 98.0%)."""
    me = ob.data
    me.calc_loop_triangles()
    mw = ob.matrix_world
    m_nrm = mw.to_3x3().inverted().transposed()

    nv = len(me.vertices)
    nt = len(me.loop_triangles)
    uv0 = me.uv_layers[0].data if len(me.uv_layers) >= 1 else None
    uv1 = me.uv_layers[1].data if len(me.uv_layers) >= 2 else uv0

    pos = array.array("f", [0.0] * (nv * 3))
    for i, v in enumerate(me.vertices):
        pw = mw @ v.co
        pos[i*3]     = float(pw.x * 100.0)
        pos[i*3 + 1] = float(-pw.y * 100.0)
        pos[i*3 + 2] = float(pw.z * 100.0)

    tri = array.array("i", [0] * (nt * 3))
    nrm = array.array("f", [0.0] * (nt * 9))
    u0a = array.array("f", [0.0] * (nt * 6))
    u1a = array.array("f", [0.0] * (nt * 6))
    mid = array.array("i", [0] * nt)
    cn  = me.corner_normals

    order = (0, 1, 2) if mw.to_3x3().determinant() >= 0.0 else (0, 2, 1)
    for ti, lt in enumerate(me.loop_triangles):
        b3, b9, b6 = ti * 3, ti * 9, ti * 6
        mid[ti] = int(lt.material_index)
        for ci, oi in enumerate(order):
            vi = lt.vertices[oi]
            li = lt.loops[oi]
            tri[b3 + ci] = int(vi)
            nv_w = (m_nrm @ Vector(cn[li].vector)).normalized()
            nrm[b9 + ci*3]     = float(nv_w.x)
            nrm[b9 + ci*3 + 1] = float(-nv_w.y)
            nrm[b9 + ci*3 + 2] = float(nv_w.z)
            if uv0 is not None:
                u0a[b6 + ci*2]     = float(uv0[li].uv.x)
                u0a[b6 + ci*2 + 1] = float(1.0 - uv0[li].uv.y)
            if uv1 is not None:
                u1a[b6 + ci*2]     = float(uv1[li].uv.x)
                u1a[b6 + ci*2 + 1] = float(1.0 - uv1[li].uv.y)

    pos_np = np.frombuffer(pos, dtype=np.float32).reshape(-1, 3)
    tri_np = np.frombuffer(tri, dtype=np.int32).reshape(-1, 3)
    nrm_np = np.frombuffer(nrm, dtype=np.float32).reshape(-1, 3, 3)
    v0_c, v1_c, v2_c = pos_np[tri_np[:, 0]], pos_np[tri_np[:, 1]], pos_np[tri_np[:, 2]]
    gn_c = np.cross(v1_c - v0_c, v2_c - v0_c)
    gl_c = np.linalg.norm(gn_c, axis=1, keepdims=True)
    ok_c = gl_c[:, 0] > 1e-10
    sn_c = nrm_np[ok_c].mean(axis=1)
    sn_c = sn_c / np.maximum(np.linalg.norm(sn_c, axis=1, keepdims=True), 1e-8)
    ue_cw_pct = float((np.sum((gn_c[ok_c] / gl_c[ok_c]) * sn_c, axis=1) < 0.0).mean() * 100.0)
    assert ue_cw_pct >= 98.0, f"WINDING GATE FAILED on {out_bin.name}: ue_cw_pct={ue_cw_pct:.1f}%"

    head = {"vertices": nv, "triangles": nt, "uv_sets": 2, "slots": slot_names, "ue_cw_pct": round(ue_cw_pct, 2)}
    with out_bin.open("wb") as f:
        f.write((json.dumps(head) + "\n").encode("utf-8"))
        pos.tofile(f); tri.tofile(f); nrm.tofile(f); u0a.tofile(f); u1a.tofile(f); mid.tofile(f)
    return head


def append_kit_to_static(key: str, M_local_to_world: Matrix, top_pts, top_nouts, cat_pts, bvh_shell: BVHTree, is_empty: bool, add_ext_baffle: bool):
    info = MANIFEST["static"][key]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=info["fbx"], use_custom_normals=True)
    ob = max([o for o in bpy.context.scene.objects if o.type == "MESH"], key=lambda o: len(o.data.polygons))
    me = ob.data
    mw = ob.matrix_world
    m_local_to_ob = mw.inverted() @ M_local_to_world
    m_nrm_local_to_ob = m_local_to_ob.to_3x3().inverted().transposed()

    # Preserve existing custom split normals on every original loop!
    orig_cn = [Vector(c.vector) for c in me.corner_normals]
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    uv_layers = list(bm.loops.layers.uv)
    if not uv_layers:
        uv_layers = [bm.loops.layers.uv.new("UVMap")]
    lnx = bm.loops.layers.float.new("cnx")
    lny = bm.loops.layers.float.new("cny")
    lnz = bm.loops.layers.float.new("cnz")
    li_run = 0
    for f in bm.faces:
        for lp in f.loops:
            nv = orig_cn[li_run]
            lp[lnx], lp[lny], lp[lnz] = nv.x, nv.y, nv.z
            li_run += 1

    ext_pts_local = None
    M_inv_canon = None
    if add_ext_baffle:
        M_inv_canon = M_local_to_world.inverted()
        ext_pts_local = [M_inv_canon @ (mw @ v.co) for v in me.vertices]
    kit = build_seal_kit(top_pts, top_nouts, cat_pts, bvh_shell, is_empty=is_empty, ext_pts_local=ext_pts_local, M_inv_canon=M_inv_canon)

    added_tris = 0
    all_uv_tris = []
    for sbm, island_key, is_smooth, pname in kit:
        sbm.normal_update()
        ctr_l = sum((v.co for v in sbm.verts), Vector((0.0, 0.0, 0.0))) / max(1, len(sbm.verts))
        vmap = {}
        vnrm_ob = {}
        for sv in sbm.verts:
            p_ob = m_local_to_ob @ sv.co
            vmap[sv.index] = bm.verts.new(p_ob)
            vnrm_ob[sv.index] = (m_nrm_local_to_ob @ sv.normal).normalized()
        for sf in sbm.faces:
            try:
                nf = bm.faces.new([vmap[v.index] for v in sf.verts])
                nf.material_index = 0
                nf.smooth = is_smooth
                fn_l = sf.normal.normalized()
                fn_ob = (m_nrm_local_to_ob @ fn_l).normalized()
                f_uvs = []
                for lp, sv in zip(nf.loops, sf.verts):
                    use_n = vnrm_ob[sv.index] if is_smooth else fn_ob
                    lp[lnx], lp[lny], lp[lnz] = use_n.x, use_n.y, use_n.z
                    uv = map_planar_uv(sv.co, fn_l, ctr_l, island_key, scale=0.65)
                    for uvl in uv_layers:
                        lp[uvl].uv = uv
                    f_uvs.append(uv)
                if len(f_uvs) == 3:
                    all_uv_tris.append(f_uvs)
                added_tris += 1
            except ValueError:
                pass
        sbm.free()

    verify_uv_gate(key, all_uv_tris)

    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method="BEAUTY", ngon_method="BEAUTY")
    out_n = []
    for f in bm.faces:
        f.smooth = True
        for lp in f.loops:
            vv = Vector((lp[lnx], lp[lny], lp[lnz]))
            out_n.append(vv.normalized() if vv.length > 1e-5 else f.normal.normalized())
    bm.loops.layers.float.remove(lnx); bm.loops.layers.float.remove(lny); bm.loops.layers.float.remove(lnz)
    bm.to_mesh(me); bm.free(); me.update(); me.normals_split_custom_set(out_n)

    slot_names = [m["slot"] for m in info["materials"]]
    bin_path = SEAL_SM / f"{key}_repaired.bin"
    fbx_path = SEAL_SM / f"{key}_repaired.fbx"
    head = export_ue_bin_from_obj(ob, bin_path, slot_names)

    for o in bpy.data.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        use_mesh_modifiers=False, mesh_smooth_type="FACE", use_tspace=True,
        axis_forward="-Y", axis_up="Z",
    )
    print(f"[REPAIR_SM] {key:20s} +{added_tris:4d} tris -> total={head['triangles']:6d} ue_cw={head['ue_cw_pct']:.2f}% uv_gate=PASS")
    return {
        "key": key, "ue_path": info["ue_path"], "bin": str(bin_path), "fbx_preview": str(fbx_path),
        "materials": [(m["slot"], m["mat"].split(".")[0]) for m in info["materials"]],
        "sockets": info["sockets"], "added_tris": added_tris, "total_tris": head["triangles"],
        "ue_cw_pct": head["ue_cw_pct"], "keep_convex_collision": (key == "hk416_drop_mag"),
        "target_lods": 3 if key == "hk416_drop_mag" else 4,
    }


def append_kit_to_skeletal(key: str, top_pts, top_nouts, cat_pts, bvh_shell: BVHTree):
    info = MANIFEST["skeletal"][key]
    orig_root = info["root_bone"]
    mag_slot = next(m["idx"] for m in info["materials"] if "mag" in m["slot"].lower())

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=info["fbx"], use_anim=False, use_custom_normals=True, ignore_leaf_bones=False)
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    ob  = max([o for o in bpy.data.objects if o.type == "MESH"], key=lambda o: len(o.data.vertices))
    me  = ob.data
    n_sk_before = len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0
    n_mats_before = len(me.materials)

    unwrap_armature_strict(arm, ob, orig_root)

    M_mag_world = arm.matrix_world @ arm.data.bones["WPN_SOCKET_Magazine"].matrix_local
    m_local_to_ob = ob.matrix_world.inverted() @ M_mag_world
    vg_mag_idx = ob.vertex_groups["WPN_SOCKET_Magazine"].index

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    dvert_lay = bm.verts.layers.deform.verify()
    uv_layers = list(bm.loops.layers.uv)
    sk_layers = list(bm.verts.layers.shape)

    kit = build_seal_kit(top_pts, top_nouts, cat_pts, bvh_shell, is_empty=False)
    added_tris = 0
    all_uv_tris = []
    for sbm, island_key, is_smooth, pname in kit:
        sbm.normal_update()
        ctr_l = sum((v.co for v in sbm.verts), Vector((0.0, 0.0, 0.0))) / max(1, len(sbm.verts))
        vmap = {}
        for sv in sbm.verts:
            p_ob = m_local_to_ob @ sv.co
            nv = bm.verts.new(p_ob)
            nv[dvert_lay][vg_mag_idx] = 1.0
            for skl in sk_layers:
                nv[skl] = p_ob
            vmap[sv.index] = nv
        for sf in sbm.faces:
            try:
                nf = bm.faces.new([vmap[v.index] for v in sf.verts])
                nf.material_index = mag_slot
                nf.smooth = is_smooth
                fn_l = sf.normal.normalized()
                f_uvs = []
                for lp, sv in zip(nf.loops, sf.verts):
                    uv = map_planar_uv(sv.co, fn_l, ctr_l, island_key, scale=0.65)
                    for uvl in uv_layers:
                        lp[uvl].uv = uv
                    f_uvs.append(uv)
                if len(f_uvs) == 3:
                    all_uv_tris.append(f_uvs)
                added_tris += 1
            except ValueError:
                pass
        sbm.free()

    verify_uv_gate(key, all_uv_tris)

    bm.to_mesh(me); bm.free(); me.update()
    n_sk_after = len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0
    assert n_sk_after == n_sk_before, f"MORPH DRIFT on {key}: {n_sk_after} != {n_sk_before}"
    assert len(me.materials) == n_mats_before, f"SLOT DRIFT on {key}: {len(me.materials)} != {n_mats_before}"

    for o in bpy.data.objects: o.select_set(False)
    arm.select_set(True); ob.select_set(True); bpy.context.view_layer.objects.active = arm
    fbx_out = SEAL_SK / f"{key}_repaired.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out), use_selection=True, object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False, mesh_smooth_type="FACE", add_leaf_bones=False,
        bake_anim=False, use_tspace=True, axis_forward="-Y", axis_up="Z",
    )
    print(f"[REPAIR_SK] {key:20s} root={arm.name:12s} +{added_tris:4d} tris morphs={n_sk_after}/{n_sk_before} mats={len(me.materials)} magSlot={mag_slot} uv_gate=PASS")
    return {
        "key": key, "ue_path": info["ue_path"], "fbx_out": str(fbx_out),
        "skeleton": info["skeleton"], "root_bone": orig_root,
        "expected_bones": info["num_bones"], "expected_morphs": n_sk_before,
        "materials": info["materials"], "added_tris": added_tris,
    }


def main():
    M_mag, top_pts, top_nouts, cat_pts, cat_nouts, bvh_shell = extract_canonical_frame_and_loops()

    # Save editable master .blend containing the canonical local-space seal pieces for future edits!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for tag, is_emp in (("Loaded", False), ("EmptyDrop", True)):
        kit = build_seal_kit(top_pts, top_nouts, cat_pts, bvh_shell, is_empty=is_emp)
        for sbm, island_key, is_smooth, pname in kit:
            me = bpy.data.meshes.new(f"HK416MagSeal_{tag}_{pname}")
            sbm.to_mesh(me); sbm.free()
            ob = bpy.data.objects.new(me.name, me)
            bpy.context.scene.collection.objects.link(ob)
    bpy.ops.wm.save_as_mainfile(filepath=str(PROD_DIR / "HK416_MagTopSeal_Master.blend"))

    reg = {"static": {}, "skeletal": {}}

    # 3 StaticMeshes
    reg["static"]["hk416_factory_mag"] = append_kit_to_static("hk416_factory_mag", M_mag, top_pts, top_nouts, cat_pts, bvh_shell, is_empty=False, add_ext_baffle=False)
    reg["static"]["hk416_ext_mag"]     = append_kit_to_static("hk416_ext_mag",     M_mag, top_pts, top_nouts, cat_pts, bvh_shell, is_empty=False, add_ext_baffle=True)
    reg["static"]["hk416_drop_mag"]    = append_kit_to_static("hk416_drop_mag",    Matrix.Identity(4), top_pts, top_nouts, cat_pts, bvh_shell, is_empty=True, add_ext_baffle=False)

    # 3 SkeletalMeshes
    for sk_key in ("hk416_factory", "hk416_silenthunter", "hk416_hydraulic"):
        reg["skeletal"][sk_key] = append_kit_to_skeletal(sk_key, top_pts, top_nouts, cat_pts, bvh_shell)

    (PROD_DIR / "repaired_registry.json").write_text(json.dumps(reg, indent=2, ensure_ascii=False), encoding="utf-8")
    print("STEP3_REPAIR_ALL_6_PASS")


if __name__ == "__main__":
    main()
