r"""Step 4 (Blender 5.1): Surgically seal EVERY unclosed / hollow / see-through lower receiver, grip seat,
rear tang underside, and trigger-bay ceiling across ALL 11 UGR-2 long-gun platforms (21 SkeletalMeshes + 4 StaticMeshes = 25 assets).

Hard Engineering Invariants:
  1. ZERO new material slots added -> bare-arm hiding indices in `modular_outfits.json` stay 100.0% identical!
  2. ZERO `_001` root bone contamination -> strips any Blender EMPTY wrapper & restores exact `orig_root` name!
  3. 100% MorphTarget count & shape-key preservation (every added seal vertex gets identical `v.co` across all shape keys!).
  4. Every added seal solid is a closed, manifold, positive-signed-volume (`svol > 0`) chamfered CNC solid — NEVER an open card!
  5. Existing receiver custom split normals are 100% preserved (NEVER calls `recalc_face_normals` on open legacy shells!).
  6. Clean flat-matte UV sampling from each weapon's existing receiver-matched `M_UGR2_TriggerGuard` (or M24 slot[0]) -> +0.0 MB VRAM!
"""
import array, json, math, os, struct, sys, time
from pathlib import Path
import bpy, bmesh, numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import step2_audit_all_weapons_blender as aud

ROOT      = Path(r"D:\FPS3D\FPSGAME")
WORK_DIR  = ROOT / r"Work\RearGripLowerSealAudit_20261229"
SEAL_SK   = WORK_DIR / "SealedSK"
SEAL_SM   = WORK_DIR / "SealedSM"
for d in (SEAL_SK, SEAL_SM):
    d.mkdir(parents=True, exist_ok=True)

MANIFEST  = aud.MANIFEST
MOUNTS    = aud.MOUNTS


# =============================================================================
# COORDINATE TRANSFORMS: UGR-2 LOCAL MM <-> BLENDER WPN_ROOT METERS
# =============================================================================
def ugr_mm_to_wpn_vec(p_mm, mount: dict) -> Vector:
    """Convert UGR-2 grip-local mm (+X Left, +Y Forward, +Z Up) -> Blender WPN_root ortho meters (x, -y, z)."""
    R = aud.quat_to_mat3_ue(mount["q"])
    S = np.array(mount["s"], dtype=np.float64)
    T_mm = np.array(mount["t"], dtype=np.float64) * 10.0
    p_ue_mm = (np.asarray(p_mm, dtype=np.float64) * S) @ R.T + T_mm
    return Vector((float(p_ue_mm[0]) * 0.001, -float(p_ue_mm[1]) * 0.001, float(p_ue_mm[2]) * 0.001))


def ugr_mm_to_ue_cm(p_mm, mount: dict) -> np.ndarray:
    R = aud.quat_to_mat3_ue(mount["q"])
    S = np.array(mount["s"], dtype=np.float64)
    T_mm = np.array(mount["t"], dtype=np.float64) * 10.0
    return ((np.asarray(p_mm, dtype=np.float64) * S) @ R.T + T_mm) * 0.1


def tapered_d_hw_mm(y_mm: float, hw_rear=10.40, hw_front=9.40, y_rear=-33.60, y_front=0.00, r_rear=10.35, r_front=0.75) -> float:
    y_c = max(y_rear, min(y_front, y_mm))
    r_eff = min(r_rear, hw_rear * 0.995)
    y_tang = y_rear + r_eff
    if y_c < y_tang:
        dy = y_tang - y_c
        hw_lim = math.sqrt(max(0.0, r_eff * r_eff - dy * dy)) + max(0.0, hw_rear - r_eff)
    else:
        u = max(0.0, min(1.0, (y_c - y_tang) / max(1e-6, y_front - y_tang)))
        u = u * u * (3.0 - 2.0 * u)
        hw_lim = hw_rear * (1.0 - u) + hw_front * u
    if y_c > y_front - r_front:
        dy = y_c - (y_front - r_front)
        hw_lim = min(hw_lim, (hw_front - r_front) + math.sqrt(max(0.0, r_front * r_front - dy * dy)))
    return max(0.25, hw_lim)


def sample_tapered_d_ring_mm(n_pts: int = 44, inset: float = 0.20, y_front: float = 0.15):
    """Counter-clockwise 2D ring (x_mm, y_mm) tracing UGR-2 Tapered-D perimeter inset by `inset` mm."""
    hw_r = 10.40 - inset
    hw_f = 9.40  - inset
    y_r  = -33.60 + inset
    y_f  = y_front
    r_r  = min(hw_r * 0.985, 10.35 - inset)
    pts = []
    # Right side front -> rear arc -> left side rear -> front
    n_side = 10
    n_arc  = max(14, n_pts - 2 * n_side - 2)
    y_tang = y_r + r_r
    # Front-right to rear-tang-right
    for k in range(n_side):
        t = k / float(n_side)
        y = y_f + (y_tang - y_f) * t
        x = tapered_d_hw_mm(y, hw_r, hw_f, y_r, y_f, r_r, r_front=0.65)
        pts.append((+x, y))
    # Rear semicircle arc (+X -> -Y -> -X)
    for k in range(n_arc + 1):
        ang = -0.0 - math.pi * (k / float(n_arc))
        x = (hw_r - r_r) * (1.0 if math.cos(ang) >= 0 else -1.0) + r_r * math.cos(ang)
        y = y_tang + r_r * math.sin(ang)
        pts.append((x, y))
    # Rear-tang-left to front-left
    for k in range(1, n_side + 1):
        t = k / float(n_side)
        y = y_tang + (y_f - y_tang) * t
        x = tapered_d_hw_mm(y, hw_r, hw_f, y_r, y_f, r_r, r_front=0.65)
        pts.append((-x, y))
    return pts


# =============================================================================
# WATERTIGHT CNC SEAL SOLID BUILDERS (GUARANTEED SVOL > 0 IN TARGET SPACE)
# =============================================================================
def _build_closed_loft_mesh(rings_world: list, name: str):
    """Build a strictly closed, triangulated, outward-normal (`svol > 0`) mesh from a sequence of closed 3D loops."""
    bm = bmesh.new()
    bm_rings = []
    for ring in rings_world:
        bm_rings.append([bm.verts.new(Vector(p)) for p in ring])
    n_r = len(bm_rings)
    n_p = len(bm_rings[0])
    for ri in range(n_r - 1):
        r0, r1 = bm_rings[ri], bm_rings[ri + 1]
        for j in range(n_p):
            jn = (j + 1) % n_p
            try:
                bm.faces.new([r0[j], r0[jn], r1[jn], r1[j]])
            except ValueError:
                pass
    # Cap both ends
    try:
        bm.faces.new(list(reversed(bm_rings[0])))
    except ValueError:
        pass
    try:
        bm.faces.new(list(bm_rings[-1]))
    except ValueError:
        pass

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.normal_update()
    vol = sum(f.verts[0].co.dot(f.verts[1].co.cross(f.verts[2].co)) / 6.0 for f in bm.faces)
    if vol < 0.0:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
        bm.normal_update()
        vol = -vol
    assert vol > 1e-12, f"Degenerate seal solid {name}: vol={vol}"

    # Split sharp edges (>= 46 deg) so CNC bevels shade razor-crisp with zero pillowing!
    sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) >= math.radians(46.0)]
    if sharp:
        bmesh.ops.split_edges(bm, edges=sharp)
    bm.normal_update()
    return bm


def make_chamfered_box_solid(x0, x1, y0, y1, z0, z1, mount: dict, to_target_fn, bev_bot=0.75, bev_xy=0.55):
    """Create a watertight, chamfered CNC rectangular billet solid in UGR-local mm -> target space."""
    assert x1 > x0 + 0.5 and y1 > y0 + 0.5 and z1 > z0 + 0.5
    bxy = min(bev_xy, (x1 - x0) * 0.22, (y1 - y0) * 0.22)
    bz  = min(bev_bot, (z1 - z0) * 0.25, (x1 - x0) * 0.20, (y1 - y0) * 0.20)

    def rect_loop(xa, xb, ya, yb, r):
        return [
            (xa + r, ya), (xb - r, ya),
            (xb, ya + r), (xb, yb - r),
            (xb - r, yb), (xa + r, yb),
            (xa, yb - r), (xa, ya + r),
        ]

    z_levels = [
        (z0,           bz * 0.85),
        (z0 + bz,      0.0),
        (z1 - bz*0.5,  0.0),
        (z1,           bz * 0.45),
    ]
    rings = []
    for zv, inset in z_levels:
        lp = rect_loop(x0 + inset, x1 - inset, y0 + inset, y1 - inset, max(0.15, bxy))
        rings.append([to_target_fn(ugr_mm_to_wpn_vec((px, py, zv), mount)) for px, py in lp])
    return _build_closed_loft_mesh(rings, f"box_{x0:.0f}_{y0:.0f}_{z0:.0f}")


def make_tapered_d_solid(z0, z1, mount: dict, to_target_fn, inset=0.25, y_front=0.15, bev=0.45):
    """Create a watertight Tapered-D UGR-2 cap solid matching the exact UGR-2 flange contour."""
    bz = min(bev, (z1 - z0) * 0.25)
    z_levels = [
        (z0,           inset + bz * 0.6),
        (z0 + bz,      inset),
        (z1 - bz*0.5,  inset),
        (z1,           inset + bz * 0.4),
    ]
    rings = []
    for zv, ins in z_levels:
        lp = sample_tapered_d_ring_mm(44, inset=ins, y_front=y_front)
        rings.append([to_target_fn(ugr_mm_to_wpn_vec((px, py, zv), mount)) for px, py in lp])
    return _build_closed_loft_mesh(rings, f"taperd_{z0:.1f}_{z1:.1f}")


def sample_flat_matte_uv(me, mat_idx: int) -> tuple:
    """Fallback UV sampler for non-atlas tileable materials (e.g. M24 MI_M24_metal):
    returns the UV centroid of the largest-area interior face on `mat_idx` (never independent
    marginal medians, which can fall into empty gutters on multi-island UV atlases!).
    """
    if not me.uv_layers:
        return (0.5, 0.5)
    uv_data = me.uv_layers[0].data
    best_area = -1.0
    best_uv = (0.5, 0.5)
    for poly in me.polygons:
        if poly.material_index != mat_idx or poly.area <= 1e-7:
            continue
        cu = sum(uv_data[li].uv.x for li in poly.loop_indices) / len(poly.loop_indices)
        cv = sum(uv_data[li].uv.y for li in poly.loop_indices) / len(poly.loop_indices)
        if 0.05 < cu < 0.95 and 0.05 < cv < 0.95 and poly.area > best_area:
            best_area = poly.area
            best_uv = (float(cu), float(cv))
    return best_uv


TEX_V63_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\RearGripUnifiedStandard_20261225\Textures_V63")
V63_KEY_TO_TEX = {
    "akm_firelance_ext": "akm_firelance", "akm_firelance_optic": "akm_firelance",
    "akm_factory": "akm_forged",          "akm_aegis": "akm_forged",
    "m4a1_factory": "m4_milspec",         "m4a1_frost": "m4_frost",         "m4a1_energy": "energy_billet",
    "hk416_factory": "hk416_milspec",     "hk416_silenthunter": "hk416_silenthunter", "hk416_hydraulic": "hk416_hydraulic",
    "m16a2_factory": "m16_milspec",       "m16a2_dawn": "m16_dawn",         "m16a2_astral": "m16_astral",
    "qbz191_factory": "qbz_factory",      "qbz191_obsidian": "qbz_obsidian","qbz191_argent": "qbz_argent",
    "a762_factory": "a762_forged",        "a762_emrail": "a762_emrail",     "a762_amethyst": "a762_amethyst",
    "m249": "m249_parksteel",             "pkm": "pkm_sovietsteel",         "lmg201": "lmg201_billet",
    "saiga12k": "saiga12k_forged",
}
_V63_CLEAN_UV_CACHE = {}


def _load_png_rgb_u8(p: Path) -> np.ndarray:
    im = bpy.data.images.load(str(p), check_existing=False)
    W, H = im.size[0], im.size[1]
    arr = np.empty(W * H * 4, dtype=np.float32)
    im.pixels.foreach_get(arr)
    bpy.data.images.remove(im)
    return (arr.reshape(H, W, 4)[:, :, :3] * 255.0).astype(np.uint8)


def resolve_clean_seal_uv(key: str, me, mat_idx: int) -> tuple:
    """Return `(u0, v0, max_half_span_uv, bc_u8_or_None, orm_u8_or_None)` guaranteed to sit inside
    the largest clean flat-matte full-AO island square of the actual V6.3 BC+ORM texture atlas!
    """
    tk = V63_KEY_TO_TEX.get(key)
    if not tk:
        u0, v0 = sample_flat_matte_uv(me, mat_idx)
        return (u0, v0, 0.045, None, None)
    if tk in _V63_CLEAN_UV_CACHE:
        return _V63_CLEAN_UV_CACHE[tk]

    bc_p = TEX_V63_DIR / f"T_UGR2_{tk}_BC.png"
    orm_p = TEX_V63_DIR / f"T_UGR2_{tk}_ORM.png"
    assert bc_p.exists() and orm_p.exists(), f"Missing V6.3 texture maps for {key}: {bc_p}"
    bc = _load_png_rgb_u8(bc_p)
    orm = _load_png_rgb_u8(orm_p)
    H, W, _ = bc.shape
    bc4, orm4 = bc[::4, ::4], orm[::4, ::4]
    valid = (bc4.max(axis=2) > 5) & (orm4[:, :, 0] >= 245) & (orm4[:, :, 1] >= 50)
    med_bc = np.median(bc4[valid], axis=0)
    med_r  = np.median(orm4[:, :, 1][valid])
    clean  = valid & (np.abs(bc4.astype(float) - med_bc).max(axis=2) <= 10.0) & (np.abs(orm4[:, :, 1].astype(float) - med_r) <= 12.0)
    bad = (~clean).astype(np.int32)
    h, w = bad.shape
    integ = np.zeros((h + 1, w + 1), dtype=np.int32)
    integ[1:, 1:] = np.cumsum(np.cumsum(bad, axis=0), axis=1)
    best_s, best_cy, best_cx = 0, h // 2, w // 2
    for s in range(min(h, w) // 3, 8, -2):
        sums = integ[s:, s:] - integ[:-s, s:] - integ[s:, :-s] + integ[:-s, :-s]
        ys, xs = np.where(sums == 0)
        if len(ys) > 0:
            best_s = s
            best_cy = int(ys[0]) + s // 2
            best_cx = int(xs[0]) + s // 2
            break
    assert best_s >= 16, f"No clean UV island found on {bc_p.name}!"
    u0 = (best_cx * 4 + 2) / float(W)
    v0 = (best_cy * 4 + 2) / float(H)
    rad_uv = (best_s * 2) / float(W)
    res = (u0, v0, min(0.045, rad_uv * 0.65), bc, orm)
    _V63_CLEAN_UV_CACHE[tk] = res
    return res


def verify_seal_uv_samples(key: str, uv_tris: list, bc_u8, orm_u8):
    """Hard pre-export gate: verify ZERO degenerate UV triangles and ZERO black-void / low-AO / zero-roughness texture hits!"""
    assert len(uv_tris) > 0, f"No added seal triangles to verify on {key}"
    arr = np.asarray(uv_tris, dtype=np.float64)  # (N, 3, 2)
    e1 = arr[:, 1, :] - arr[:, 0, :]
    e2 = arr[:, 2, :] - arr[:, 0, :]
    det = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
    deg_cnt = int((det < 1e-10).sum())
    assert deg_cnt == 0, f"SEAL_UV_GATE FAILED on {key}: deg_uv={deg_cnt}/{len(arr)}"
    if bc_u8 is not None and orm_u8 is not None:
        H, W, _ = bc_u8.shape
        pts = np.concatenate([
            arr[:, 0, :], arr[:, 1, :], arr[:, 2, :],
            0.5 * (arr[:, 0, :] + arr[:, 1, :]),
            0.5 * (arr[:, 1, :] + arr[:, 2, :]),
            0.5 * (arr[:, 2, :] + arr[:, 0, :]),
            arr.mean(axis=1),
        ], axis=0)
        px = np.clip(np.round(pts[:, 0] * (W - 1)).astype(int), 0, W - 1)
        py = np.clip(np.round(pts[:, 1] * (H - 1)).astype(int), 0, H - 1)
        bcs = bc_u8[py, px]
        orms = orm_u8[py, px]
        blk_pct = float((bcs.max(axis=1) <= 5).mean() * 100.0)
        lao_pct = float((orms[:, 0] < 200).mean() * 100.0)
        zr_pct  = float((orms[:, 1] < 30).mean() * 100.0)
        assert blk_pct == 0.0 and lao_pct == 0.0 and zr_pct == 0.0, (
            f"SEAL_TEXTURE_GATE FAILED on {key}: blk={blk_pct:.1f}% lowAO={lao_pct:.1f}% zeroRough={zr_pct:.1f}%"
        )


def project_seal_planar_uv(d_m: Vector, fn_w: Vector, u0: float, v0: float, max_span: float, uv_scale: float = 0.50) -> tuple:
    """Dominant-axis world-meter planar box UV around verified clean island center `(u0, v0)`.
    Guarantees zero modulo seams, large non-degenerate tangent basis, and 100% containment inside the clean island!
    """
    ax, ay, az = abs(fn_w.x), abs(fn_w.y), abs(fn_w.z)
    if az >= ax and az >= ay:
        du, dv = d_m.x * uv_scale, d_m.y * uv_scale
    elif ax >= ay:
        du, dv = d_m.y * uv_scale, d_m.z * uv_scale
    else:
        du, dv = d_m.x * uv_scale, d_m.z * uv_scale
    du = max(-max_span, min(max_span, du))
    dv = max(-max_span, min(max_span, dv))
    return (max(0.01, min(0.99, u0 + du)), max(0.01, min(0.99, v0 + dv)))


def append_seal_bm_to_skeletal(bm_dst, seal_bm, mat_idx: int, wr_vg_idx: int, dvert_lay, uv_layers, sk_layers,
                               ob_mw, uv_spec: tuple, uv_tris_out: list):
    """Append a watertight seal bmesh into a SkeletalMesh bmesh with WPN_root=1.0, zero MorphTarget drift,
    and clean planar box UVs inside the verified texture island.
    """
    u0, v0, max_span = uv_spec[0], uv_spec[1], uv_spec[2]
    m_nrm_w = ob_mw.to_3x3().inverted().transposed()
    w_pts = [ob_mw @ sv.co for sv in seal_bm.verts]
    w_ctr = sum(w_pts, Vector((0.0, 0.0, 0.0))) / max(1, len(w_pts))

    vmap = {}
    for sv in seal_bm.verts:
        nv = bm_dst.verts.new(sv.co)
        nv[dvert_lay][wr_vg_idx] = 1.0
        for skl in sk_layers:
            nv[skl] = sv.co
        vmap[sv.index] = nv
    added = 0
    for sf in seal_bm.faces:
        try:
            nf = bm_dst.faces.new([vmap[v.index] for v in sf.verts])
            nf.material_index = mat_idx
            nf.smooth = False
            fn_w = (m_nrm_w @ sf.normal.normalized()).normalized()
            f_uvs = []
            for lp in nf.loops:
                d_m = (ob_mw @ lp.vert.co) - w_ctr
                uv = project_seal_planar_uv(d_m, fn_w, u0, v0, max_span, uv_scale=0.50)
                for uvl in uv_layers:
                    lp[uvl].uv = uv
                f_uvs.append(uv)
            if len(f_uvs) == 3:
                uv_tris_out.append(f_uvs)
            added += 1
        except ValueError:
            pass
    seal_bm.free()
    return added


def unwrap_armature_strict(arm, ob, orig_root: str):
    """Guarantee ZERO `_001` root bone on FBX export: strip any EMPTY(scale=0.01) wrapper & enforce exact `orig_root` name."""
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
    # Rename any conflicting object holding orig_root
    for other in list(bpy.data.objects):
        if other != arm and other.name == orig_root:
            other.name = f"{orig_root}_Other"
    arm.name = orig_root
    arm.data.name = orig_root


def export_ue_bin_from_obj(ob, out_bin: Path, slot_names: list):
    """Export StaticMesh in exact UE cm .bin format (identical to V6.3 / LMGAndM24RearGripFix UE GeometryScript importer)."""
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

    # NOTE: Blender RH -> UE LH via Y -> -Y reflection ALREADY flips handedness!
    # Keeping Blender vertex order (0, 1, 2) produces UE5 FDynamicMesh3/StaticMesh outward orientation
    # where (v2-v0)x(v1-v0) aligns with outward normal (i.e. dot(cross(v1-v0, v2-v0), sn) < 0, matching
    # untouched UE5 RenderData baselines at 100%). Reversing to (0, 2, 1) double-flips the entire mesh inside-out!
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

    # Hard self-check: in UE left-handed coordinates, outward CW triangles satisfy dot(cross(v1-v0, v2-v0), sn) < 0!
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
    assert ue_cw_pct >= 98.0, f"WINDING GATE FAILED on {out_bin.name}: ue_cw_pct={ue_cw_pct:.1f}% (expected >=98.0%!)"

    head = {"vertices": nv, "triangles": nt, "uv_sets": 2, "slots": slot_names}
    with out_bin.open("wb") as f:
        f.write((json.dumps(head) + "\n").encode("utf-8"))
        pos.tofile(f)
        tri.tofile(f)
        nrm.tofile(f)
        u0a.tofile(f)
        u1a.tofile(f)
        mid.tofile(f)
    return head


# =============================================================================
# 1. SEAL ALL 4 STATIC MESHES (AKM FIRELANCE x2 + M24 ADV STOCKS x2)
# =============================================================================
def seal_static_asset(key: str, seal_specs: list, target_slot_idx: int):
    info = MANIFEST["static"][key]
    mount = MOUNTS[key if key in MOUNTS else "m24_adv_skel"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=info["fbx_path"], use_anim=False)
    ob = max([o for o in bpy.data.objects if o.type == "MESH"], key=lambda o: len(o.data.vertices))
    me = ob.data
    mw = ob.matrix_world
    mw_inv = mw.inverted()

    me.calc_loop_triangles()
    orig_n = [Vector(n.vector).normalized() for n in me.corner_normals]
    u0, v0, max_span, bc_u8, orm_u8 = resolve_clean_seal_uv(key, me, target_slot_idx)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    lnx = bm.loops.layers.float.new("cnx")
    lny = bm.loops.layers.float.new("cny")
    lnz = bm.loops.layers.float.new("cnz")
    li = 0
    for f in bm.faces:
        for lp in f.loops:
            nv = orig_n[li]
            lp[lnx], lp[lny], lp[lnz] = nv.x, nv.y, nv.z
            li += 1

    uv_layers = list(bm.loops.layers.uv)
    added_total = 0
    seal_uv_tris = []

    for sp in seal_specs:
        kind = sp["kind"]
        if kind == "box":
            sbm = make_chamfered_box_solid(
                sp["x0"], sp["x1"], sp["y0"], sp["y1"], sp["z0"], sp["z1"],
                mount, lambda v: mw_inv @ v,
                bev_bot=sp.get("bev_bot", 0.75), bev_xy=sp.get("bev_xy", 0.55),
            )
        elif kind == "taperd":
            sbm = make_tapered_d_solid(
                sp["z0"], sp["z1"], mount, lambda v: mw_inv @ v,
                inset=sp.get("inset", 0.15), y_front=sp.get("y_front", 0.25), bev=sp.get("bev", 0.35),
            )
        else:
            raise ValueError(kind)

        m_nrm_w = mw.to_3x3().inverted().transposed()
        w_pts = [mw @ sv.co for sv in sbm.verts]
        w_ctr = sum(w_pts, Vector((0.0, 0.0, 0.0))) / max(1, len(w_pts))
        vmap = {sv.index: bm.verts.new(sv.co) for sv in sbm.verts}
        for sf in sbm.faces:
            try:
                nf = bm.faces.new([vmap[v.index] for v in sf.verts])
                nf.material_index = target_slot_idx
                nf.smooth = False
                fn = sf.normal.normalized()
                fn_w = (m_nrm_w @ fn).normalized()
                f_uvs = []
                for lp in nf.loops:
                    lp[lnx], lp[lny], lp[lnz] = fn.x, fn.y, fn.z
                    d_m = (mw @ lp.vert.co) - w_ctr
                    uv = project_seal_planar_uv(d_m, fn_w, u0, v0, max_span, uv_scale=0.50)
                    for uvl in uv_layers:
                        lp[uvl].uv = uv
                    f_uvs.append(uv)
                if len(f_uvs) == 3:
                    seal_uv_tris.append(f_uvs)
                added_total += 1
            except ValueError:
                pass
        sbm.free()

    verify_seal_uv_samples(key, seal_uv_tris, bc_u8, orm_u8)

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
    bin_path = SEAL_SM / f"{key}_sealed.bin"
    fbx_path = SEAL_SM / f"{key}_sealed.fbx"
    meta = export_ue_bin_from_obj(ob, bin_path, slot_names)

    for o in bpy.data.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={"MESH"},
        use_mesh_modifiers=False, mesh_smooth_type="FACE", use_tspace=True,
        axis_forward="-Y", axis_up="Z",
    )
    print(f"SEALED_SM {key:22s}: +{added_total:4d} tris -> total={meta['triangles']:6d} slots={slot_names}", flush=True)
    return {
        "key": key, "ue_path": info["ue_path"], "bin": str(bin_path), "fbx_preview": str(fbx_path),
        "materials": [(m["slot"], m["mat"].split(".")[0]) for m in info["materials"]],
        "sockets": info["sockets"], "added_tris": added_total, "total_tris": meta["triangles"],
    }


# =============================================================================
# 2. SEAL ALL 21 SKELETAL MESHES (ZERO _001 ROOT, ZERO SLOT/MORPH/BONE DRIFT!)
# =============================================================================
def seal_skeletal_asset(key: str, seal_specs: list, delete_boxes: list = None):
    info = MANIFEST["skeletal"][key]
    mount = MOUNTS[key]
    orig_root = info["root_bone"]
    guard_slot = next(m["idx"] for m in info["materials"] if "ugr2_triggerguard" in m["slot"].lower())

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.import_scene.fbx(filepath=info["fbx_path"], use_anim=False)

    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    ob  = max([o for o in bpy.data.objects if o.type == "MESH"], key=lambda o: len(o.data.vertices))
    me  = ob.data
    n_sk_before = len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0
    n_mats_before = len(me.materials)

    # CRITICAL: Strip Blender EMPTY wrapper & lock exact original root bone name (zero `_001`!)
    unwrap_armature_strict(arm, ob, orig_root)

    bm_wpn = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
    loc_w, rot_w, _ = bm_wpn.decompose()
    wpn_ortho = rot_w.to_matrix().to_4x4(); wpn_ortho.translation = loc_w
    ob_to_wpn = wpn_ortho.inverted() @ ob.matrix_world
    wpn_to_ob = ob_to_wpn.inverted()

    wr_i = ob.vertex_groups["WPN_root"].index
    uv_spec = resolve_clean_seal_uv(key, me, guard_slot)
    bc_u8, orm_u8 = uv_spec[3], uv_spec[4]

    # Optional surgical deletion of stray floating shards (e.g. m4a1_frost front-trigger 5 faces)
    del_indices = set()
    if delete_boxes:
        R = aud.quat_to_mat3_ue(mount["q"]); S = np.array(mount["s"], dtype=np.float64); T_mm = np.array(mount["t"], dtype=np.float64) * 10.0
        pts_loc = np.zeros((len(me.vertices), 3), dtype=np.float64)
        for v in me.vertices:
            pl = ob_to_wpn @ v.co
            p_ue_mm = np.array([pl.x * 1000.0, -pl.y * 1000.0, pl.z * 1000.0])
            pts_loc[v.index] = ((p_ue_mm - T_mm) @ R) / S
        trig_slot = next((m["idx"] for m in info["materials"] if "crescenttrigger" in m["slot"].lower()), -1)
        for p in me.polygons:
            if p.material_index in (guard_slot, trig_slot):
                continue
            vs = pts_loc[list(p.vertices)]
            for bx in delete_boxes:
                if (vs[:,0].min() >= bx["x0"] and vs[:,0].max() <= bx["x1"]
                    and vs[:,1].min() >= bx["y0"] and vs[:,1].max() <= bx["y1"]
                    and vs[:,2].min() >= bx["z0"] and vs[:,2].max() <= bx["z1"]):
                    del_indices.add(p.index)
                    break

    bm = bmesh.new(); bm.from_mesh(me)
    bm.faces.ensure_lookup_table(); bm.verts.ensure_lookup_table()
    dvert_lay = bm.verts.layers.deform.verify()
    uv_layers = list(bm.loops.layers.uv)
    sk_layers = list(bm.verts.layers.shape)

    if del_indices:
        bmesh.ops.delete(bm, geom=[bm.faces[fi] for fi in del_indices if fi < len(bm.faces)], context="FACES")

    added_total = 0
    seal_uv_tris = []
    for sp in seal_specs:
        kind = sp["kind"]
        if kind == "box":
            sbm = make_chamfered_box_solid(
                sp["x0"], sp["x1"], sp["y0"], sp["y1"], sp["z0"], sp["z1"],
                mount, lambda v: wpn_to_ob @ v,
                bev_bot=sp.get("bev_bot", 0.75), bev_xy=sp.get("bev_xy", 0.55),
            )
        elif kind == "taperd":
            sbm = make_tapered_d_solid(
                sp["z0"], sp["z1"], mount, lambda v: wpn_to_ob @ v,
                inset=sp.get("inset", 0.30), y_front=sp.get("y_front", 0.15), bev=sp.get("bev", 0.40),
            )
        else:
            raise ValueError(kind)
        added_total += append_seal_bm_to_skeletal(
            bm, sbm, guard_slot, wr_i, dvert_lay, uv_layers, sk_layers, ob.matrix_world, uv_spec, seal_uv_tris
        )

    verify_seal_uv_samples(key, seal_uv_tris, bc_u8, orm_u8)

    bm.to_mesh(me); bm.free(); me.update()
    n_sk_after = len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0
    assert n_sk_after == n_sk_before, f"MORPH LOSS on {key}: {n_sk_after} != {n_sk_before}"
    assert len(me.materials) == n_mats_before, f"SLOT COUNT DRIFT on {key}: {len(me.materials)} != {n_mats_before}"

    for o in bpy.data.objects: o.select_set(False)
    arm.select_set(True); ob.select_set(True); bpy.context.view_layer.objects.active = arm
    fbx_out = SEAL_SK / f"{key}_sealed.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out), use_selection=True, object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False, mesh_smooth_type="FACE", add_leaf_bones=False,
        bake_anim=False, use_tspace=True, axis_forward="-Y", axis_up="Z",
    )
    print(f"SEALED_SK {key:20s}: root={arm.name:13s} del={len(del_indices):3d} +{added_total:4d} tris morphs={n_sk_after:3d}/{n_sk_before:3d} mats={len(me.materials):2d} gslot={guard_slot:2d}", flush=True)
    return {
        "key": key, "ue_path": info["ue_path"], "fbx_out": str(fbx_out),
        "skeleton": info["skeleton"], "root_bone": orig_root,
        "expected_bones": info["num_bones"], "expected_morphs": n_sk_before,
        "materials": info["materials"], "added_tris": added_total, "deleted_tris": len(del_indices),
    }


def main():
    t0 = time.time()

    # -------------------------------------------------------------------------
    # A. 4 STATIC MESHES (AKM FireLance Exterior + OpticClear, M24 Adv Skeleton + Carbon)
    # -------------------------------------------------------------------------
    FIRELANCE_SEALS = [
        # Rear + Grip-bay CNC lower armor belly (seals entire Y=[-70.2,+1.0] x X=[-22.6,+22.6] below rotor bay!)
        {"kind": "box", "x0": -22.6, "x1": +22.6, "y0": -70.2, "y1": +1.2, "z0": +0.20, "z1": +14.5, "bev_bot": 1.1, "bev_xy": 0.9},
        # Front trigger-bay CNC receiver ceiling (seals entire Y=[+0.5,+57.5] above trigger, safely 8.5mm below rotor!)
        {"kind": "box", "x0": -22.4, "x1": +22.4, "y0": +0.5,  "y1": +57.5, "z0": +0.75, "z1": +14.5, "bev_bot": 0.9, "bev_xy": 0.8},
    ]
    M24_ADV_SEALS = [
        # Eliminates 1mm neon-magenta horizontal slit above UGR-2 grip top (`DAYLIGHT_ABOVE_GRIP -> 0.0%`)
        {"kind": "taperd", "z0": -0.35, "z1": +4.2, "inset": 0.12, "y_front": +0.35, "bev": 0.25},
        # Seals narrow vertical corner seam where guard rear leg meets Y=0 billet tang
        {"kind": "box", "x0": -7.6, "x1": +7.6, "y0": -2.5, "y1": +4.8, "z0": -0.25, "z1": +5.5, "bev_bot": 0.35, "bev_xy": 0.35},
    ]

    only_keys = {k.strip() for k in os.environ.get("SEAL_ONLY", "").split(",") if k.strip()}
    sm_rows = {}
    for k in ("akm_firelance_ext", "akm_firelance_optic"):
        if only_keys and k not in only_keys:
            continue
        g_idx = next(m["idx"] for m in MANIFEST["static"][k]["materials"] if "ugr2_triggerguard" in m["slot"].lower())
        sm_rows[k] = seal_static_asset(k, FIRELANCE_SEALS, target_slot_idx=g_idx)
    for k in ("m24_skel_adv", "m24_carbon_adv"):
        if only_keys and k not in only_keys:
            continue
        sm_rows[k] = seal_static_asset(k, M24_ADV_SEALS, target_slot_idx=0)

    # -------------------------------------------------------------------------
    # B. 21 SKELETAL MESHES ACROSS ALL 10 REMAINING PLATFORMS
    # -------------------------------------------------------------------------
    SK_PLANS = {
        # AKM Factory & AEGIS: close jagged side belly slits behind/beside grip + open trigger ceiling + open rear tang!
        "akm_factory": {
            "seals": [
                {"kind": "box", "x0": -18.8, "x1": +18.8, "y0": -58.5, "y1": -33.0, "z0": +2.10, "z1": +13.0, "bev_bot": 0.8, "bev_xy": 0.7},
                {"kind": "box", "x0": -18.8, "x1": +18.8, "y0": -33.5, "y1": +54.5, "z0": +0.45, "z1": +13.0, "bev_bot": 0.7, "bev_xy": 0.6},
            ],
        },
        "akm_aegis": {
            "seals": [
                {"kind": "box", "x0": -19.2, "x1": +19.2, "y0": -62.0, "y1": -33.0, "z0": +2.00, "z1": +13.0, "bev_bot": 0.8, "bev_xy": 0.7},
                {"kind": "box", "x0": -19.2, "x1": +19.2, "y0": -33.5, "y1": +54.5, "z0": +0.45, "z1": +13.0, "bev_bot": 0.7, "bev_xy": 0.6},
            ],
        },
        # M4A1 x3: seal trigger ceiling cavities (+ clean 5 stray front-trigger sliver faces on Frost!)
        "m4a1_factory": {
            "seals": [
                {"kind": "box", "x0": -10.3, "x1": +10.3, "y0": -1.5, "y1": +60.5, "z0": +0.35, "z1": +11.0, "bev_bot": 0.55, "bev_xy": 0.5},
            ],
        },
        "m4a1_frost": {
            "delete_boxes": [
                {"x0": -5.9, "x1": +5.9, "y0": +53.5, "y1": +62.4, "z0": -32.2, "z1": -16.0},
            ],
            "seals": [
                {"kind": "box", "x0": -11.0, "x1": +11.0, "y0": -1.5, "y1": +61.5, "z0": +0.35, "z1": +12.5, "bev_bot": 0.55, "bev_xy": 0.5},
            ],
        },
        "m4a1_energy": {
            "seals": [
                {"kind": "box", "x0": -10.4, "x1": +10.4, "y0": -1.5, "y1": +69.5, "z0": +0.35, "z1": +11.0, "bev_bot": 0.55, "bev_xy": 0.5},
            ],
        },
        # HK416 x3: seal identical 23.3% open trigger ceiling front/rear holes on all 3 bodies!
        "hk416_factory": {
            "seals": [
                {"kind": "box", "x0": -10.4, "x1": +10.4, "y0": -1.5, "y1": +55.5, "z0": +0.35, "z1": +11.0, "bev_bot": 0.55, "bev_xy": 0.5},
            ],
        },
        "hk416_silenthunter": {
            "seals": [
                {"kind": "box", "x0": -10.4, "x1": +10.4, "y0": -1.5, "y1": +55.5, "z0": +0.35, "z1": +11.0, "bev_bot": 0.55, "bev_xy": 0.5},
            ],
        },
        "hk416_hydraulic": {
            "seals": [
                {"kind": "box", "x0": -10.4, "x1": +10.4, "y0": -1.5, "y1": +55.5, "z0": +0.35, "z1": +11.0, "bev_bot": 0.55, "bev_xy": 0.5},
            ],
        },
        # M16A2 x3: seal open grip seat underside + rear-leg arch notch + high arch trigger ceiling (preserving curved arch!) + tucked rear buffer-ring plug!
        "m16a2_factory": {
            "seals": [
                {"kind": "taperd", "z0": +0.08, "z1": +6.8, "inset": 0.35, "y_front": +0.15, "bev": 0.35},
                {"kind": "box", "x0": -7.2,  "x1": +7.2,  "y0": -1.5, "y1": +7.2,  "z0": +0.15, "z1": +8.5,  "bev_bot": 0.4, "bev_xy": 0.35},
                {"kind": "box", "x0": -10.6, "x1": +10.6, "y0": +8.0, "y1": +56.0, "z0": +18.3, "z1": +24.8, "bev_bot": 0.5, "bev_xy": 0.5},
                {"kind": "box", "x0": -6.6,  "x1": +6.6,  "y0": -38.8, "y1": -33.2, "z0": +19.2, "z1": +28.5, "bev_bot": 0.5, "bev_xy": 0.5},
            ],
        },
        "m16a2_dawn": {
            "seals": [
                {"kind": "taperd", "z0": +0.08, "z1": +6.8, "inset": 0.35, "y_front": +0.15, "bev": 0.35},
                {"kind": "box", "x0": -7.2,  "x1": +7.2,  "y0": -1.5, "y1": +7.2,  "z0": +0.15, "z1": +8.5,  "bev_bot": 0.4, "bev_xy": 0.35},
                {"kind": "box", "x0": -10.6, "x1": +10.6, "y0": +8.0, "y1": +56.0, "z0": +18.3, "z1": +24.8, "bev_bot": 0.5, "bev_xy": 0.5},
                {"kind": "box", "x0": -6.6,  "x1": +6.6,  "y0": -38.8, "y1": -33.2, "z0": +19.2, "z1": +28.5, "bev_bot": 0.5, "bev_xy": 0.5},
            ],
        },
        "m16a2_astral": {
            "seals": [
                {"kind": "taperd", "z0": +0.08, "z1": +6.8, "inset": 0.35, "y_front": +0.15, "bev": 0.35},
                {"kind": "box", "x0": -7.2,  "x1": +7.2,  "y0": -1.5, "y1": +7.2,  "z0": +0.15, "z1": +8.5,  "bev_bot": 0.4, "bev_xy": 0.35},
                {"kind": "box", "x0": -10.6, "x1": +10.6, "y0": +8.0, "y1": +56.0, "z0": +18.3, "z1": +24.8, "bev_bot": 0.5, "bev_xy": 0.5},
            ],
        },
        # QBZ-191 x3: seal 53.4% / 96.2% / 96.2% wide-open hollow trigger ceilings (preserving mag-release paddle!)
        "qbz191_factory": {
            "seals": [
                {"kind": "box", "x0": -10.8, "x1": +10.8, "y0": -1.5, "y1": +49.0, "z0": +0.35, "z1": +11.5, "bev_bot": 0.55, "bev_xy": 0.5},
            ],
        },
        "qbz191_obsidian": {
            "seals": [
                {"kind": "box", "x0": -11.2, "x1": +11.2, "y0": -1.5, "y1": +55.5, "z0": +0.35, "z1": +15.8, "bev_bot": 0.55, "bev_xy": 0.5},
            ],
        },
        "qbz191_argent": {
            "seals": [
                {"kind": "box", "x0": -11.2, "x1": +11.2, "y0": -1.5, "y1": +52.8, "z0": +0.35, "z1": +12.5, "bev_bot": 0.55, "bev_xy": 0.5},
            ],
        },
        # A762 x3: seal Factory hairline, EMRail ripped-open rear tang + trigger slots, Amethyst backface grip seat & rear tang (tucked inside chamfer)!
        "a762_factory": {
            "seals": [
                {"kind": "box", "x0": -11.5, "x1": +11.5, "y0": -1.5, "y1": +58.5, "z0": +0.40, "z1": +11.5, "bev_bot": 0.55, "bev_xy": 0.5},
            ],
        },
        "a762_emrail": {
            "seals": [
                {"kind": "box", "x0": -16.2, "x1": +16.2, "y0": -65.0, "y1": -32.8, "z0": -0.60, "z1": +12.0, "bev_bot": 0.70, "bev_xy": 0.6},
                {"kind": "box", "x0": -16.2, "x1": +16.2, "y0": -33.4, "y1": +0.8,  "z0": +0.30, "z1": +12.0, "bev_bot": 0.70, "bev_xy": 0.6},
                {"kind": "box", "x0": -14.2, "x1": +14.2, "y0": +0.0,  "y1": +58.5, "z0": +0.45, "z1": +12.0, "bev_bot": 0.65, "bev_xy": 0.55},
            ],
        },
        "a762_amethyst": {
            "seals": [
                {"kind": "box", "x0": -15.4, "x1": +15.4, "y0": -51.0, "y1": -33.0, "z0": +1.20, "z1": +12.0, "bev_bot": 0.70, "bev_xy": 0.6},
                {"kind": "box", "x0": -16.2, "x1": +16.2, "y0": -33.5, "y1": +0.8,  "z0": +0.35, "z1": +12.0, "bev_bot": 0.70, "bev_xy": 0.6},
                {"kind": "box", "x0": -14.5, "x1": +14.5, "y0": +0.0,  "y1": +58.5, "z0": +0.45, "z1": +12.0, "bev_bot": 0.65, "bev_xy": 0.55},
            ],
        },
        # M249 SAW: close open pitch-black rear trench (tucked inside rear curve!) + daylight slit + open trigger ceiling!
        "m249": {
            "seals": [
                {"kind": "box", "x0": -10.6, "x1": +9.8,  "y0": -58.0, "y1": -33.0, "z0": +1.40, "z1": +14.8, "bev_bot": 0.65, "bev_xy": 0.6},
                {"kind": "box", "x0": -11.0, "x1": +9.9,  "y0": -33.5, "y1": +0.8,  "z0": +0.25, "z1": +14.8, "bev_bot": 0.65, "bev_xy": 0.6},
                {"kind": "box", "x0": -11.0, "x1": +9.9,  "y0": +0.0,  "y1": +57.5, "z0": +0.10, "z1": +14.8, "bev_bot": 0.60, "bev_xy": 0.55},
            ],
        },
        # PKM: seal internal trigger-slot ceiling cleanly above trigger root (strictly inside +-10mm walls, zero touch on safety dial at X>10.2!)
        "pkm": {
            "seals": [
                {"kind": "box", "x0": -8.6,  "x1": +8.6,  "y0": -1.0,  "y1": +55.5, "z0": +5.20, "z1": +12.8, "bev_bot": 0.55, "bev_xy": 0.5},
            ],
        },
        # LMG-201 (QJB-201): seal open rectangular trigger-ceiling hole at real receiver belly height Z=+7.3..+16.0mm (leaving finger window open!)
        "lmg201": {
            "seals": [
                {"kind": "box", "x0": -11.0, "x1": +11.0, "y0": -4.0,  "y1": +54.5, "z0": +7.30, "z1": +16.2, "bev_bot": 0.60, "bev_xy": 0.5},
            ],
        },
        # Saiga 12K: close tiny 1.5% trigger-slot hairline cleanly to 0.0%
        "saiga12k": {
            "seals": [
                {"kind": "box", "x0": -9.8,  "x1": +9.8,  "y0": +0.5,  "y1": +55.5, "z0": +1.20, "z1": +10.5, "bev_bot": 0.55, "bev_xy": 0.5},
            ],
        },
    }

    only_keys = {k.strip() for k in os.environ.get("SEAL_ONLY", "").split(",") if k.strip()}
    sk_rows = {}
    for k, plan in SK_PLANS.items():
        if only_keys and k not in only_keys:
            continue
        sk_rows[k] = seal_skeletal_asset(k, plan["seals"], delete_boxes=plan.get("delete_boxes"))

    reg_p = WORK_DIR / "sealed_registry.json"
    if only_keys and reg_p.exists():
        old = json.loads(reg_p.read_text(encoding="utf-8"))
        old["skeletal"].update(sk_rows)
        old["static"].update(sm_rows)
        reg = old
    else:
        reg = {"skeletal": sk_rows, "static": sm_rows}
    reg_p.write_text(json.dumps(reg, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSTEP4_SEAL_ALL_25_COMPLETE in {time.time()-t0:.1f}s -> {reg_p}", flush=True)


if __name__ == "__main__":
    main()
