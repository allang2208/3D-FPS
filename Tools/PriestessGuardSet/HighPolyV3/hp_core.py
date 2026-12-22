"""High-Poly Sculpting Core (Blender 5.1 BMesh + SubD + Bevel + Solidify + Real 3D Chainmail + Organic Feathers)
for Priestess Guard Heavy Gothic Armor ('秘陵祭卫重铠', PriestessGuardSet20261222 — HighPoly V3 Master).

Strictly fitted to real SK_Jason_Base 342-bone male anatomy (UE cm -> Blender m via 180-deg Z-rot:
  Front = -Y_bl, Back = +Y_bl, Character Left = -X_bl [Viewer Right], Up = +Z_bl).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector
import numpy as np


def gauss1d(arr, sigma: float, axis: int = 0, mode: str = "nearest"):
    """Pure-NumPy 1D Gaussian filter (zero SciPy dependency inside Blender Python)."""
    if sigma <= 1e-4:
        return arr.copy()
    rad = max(1, int(math.ceil(3.0 * sigma)))
    x = np.arange(-rad, rad + 1, dtype=np.float64)
    k = np.exp(-0.5 * (x / sigma) ** 2)
    k /= k.sum()
    a = np.moveaxis(np.asarray(arr, dtype=np.float64), axis, -1)
    pad_mode = "wrap" if mode == "wrap" else "edge"
    ap = np.pad(a, [(0, 0)] * (a.ndim - 1) + [(rad, rad)], mode=pad_mode)
    out = np.zeros_like(a)
    for idx, w in enumerate(k):
        out += w * ap[..., idx : idx + a.shape[-1]]
    return np.moveaxis(out, -1, axis)

P = Path("D:/FPS3D/FPSGAME")
DONOR_SET = P / "SourceAssets/ModernTacticalSet20261113"
FAB_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ObeliskCourtLords/ShadowWidow/RigRobe_V3_20261220/Fab")
HP_OUT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/HighPolyV3")
HP_REV = Path("F:/FPSGAMEData/ArtReviews/PriestessGuardSet20261222/HighPolyV3")
ART_REV = Path("C:/Users/allan/.gemini/antigravity/brain/e6a82437-bb30-4b9a-bab4-6302470af524/pg_hp_v3_review")

for _d in (HP_OUT, HP_REV, ART_REV):
    _d.mkdir(parents=True, exist_ok=True)


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def ue_to_bl(p):
    """Convert UE5 cm (X=Left, Y=Fwd, Z=Up) -> Blender m (X=-Left, Y=-Fwd [Front View], Z=Up)."""
    arr = np.asarray(p, dtype=np.float64)
    out = np.empty_like(arr)
    out[..., 0] = -arr[..., 0] * 0.01
    out[..., 1] = -arr[..., 1] * 0.01
    out[..., 2] = arr[..., 2] * 0.01
    return out


def ue_dir_to_bl(v):
    arr = np.asarray(v, dtype=np.float64)
    out = np.empty_like(arr)
    out[..., 0] = -arr[..., 0]
    out[..., 1] = -arr[..., 1]
    out[..., 2] = arr[..., 2]
    return unit(out)


def ensure_collection(name: str, parent=None):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(col)
    return col


def link_obj(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def assign_mat(obj, mat_name: str):
    mat = bpy.data.materials.get(mat_name)
    if mat is None:
        mat = bpy.data.materials.new(mat_name)
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)
    return mat


def set_smooth_all(me):
    if len(me.polygons) > 0:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))


def finalize_hp_object(
    obj,
    mat_name: str,
    col,
    solidify_mm: float = 0.0,
    solidify_offset: float = -1.0,
    subsurf: int = 0,
    bevel_mm: float = 0.0,
    bevel_segs: int = 3,
    bevel_angle_deg: float = 28.0,
    apply_mods: bool = False,
):
    """Apply museum-grade high-poly modifier stack: SubD -> Solidify -> Angle Bevel -> Weighted Normals."""
    link_obj(obj, col)
    assign_mat(obj, mat_name)
    set_smooth_all(obj.data)

    if subsurf > 0:
        m = obj.modifiers.new("SubD", "SUBSURF")
        m.levels = subsurf
        m.render_levels = subsurf
        m.boundary_smooth = "PRESERVE_CORNERS"

    if abs(solidify_mm) > 1e-4:
        m = obj.modifiers.new("Solidify", "SOLIDIFY")
        m.thickness = abs(solidify_mm) * 0.001
        m.offset = float(solidify_offset)
        # Prevent even-offset normal spike explosion on paper-thin organic feather tips (<1.2 mm)!
        m.use_even_offset = (abs(solidify_mm) >= 1.2)
        m.use_rim = True
        m.use_quality_normals = True

    if bevel_mm > 1e-4:
        m = obj.modifiers.new("Bevel", "BEVEL")
        m.width = bevel_mm * 0.001
        m.segments = bevel_segs
        m.limit_method = "ANGLE"
        m.angle_limit = math.radians(bevel_angle_deg)
        m.harden_normals = False
        m.use_clamp_overlap = True

    wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    wn.keep_sharp = True

    if apply_mods:
        bpy.context.view_layer.objects.active = obj
        for mod in list(obj.modifiers):
            try:
                bpy.ops.object.modifier_apply(modifier=mod.name)
            except Exception:
                pass
    return obj


def create_grid_surface(
    name: str,
    pts_ue: np.ndarray,
    col,
    mat_name: str = "HP_BlackenedSteel",
    wrap_u: bool = False,
    crease_u: tuple[int, ...] = (),
    crease_v: tuple[int, ...] = (),
    crease_val: float = 0.85,
    uv_grid: np.ndarray | None = None,
    solidify_mm: float = 3.2,
    solidify_offset: float = -1.0,
    subsurf: int = 2,
    bevel_mm: float = 1.0,
    ref_outward_ue: np.ndarray | None = None,
):
    """Build a clean quad-topology high-poly armor plate in Blender from a (Nu, Nv, 3) UE-cm point grid,
    with sharp Gothic SubD edge creases along ridges, solidified wall thickness, and chamfered forged bevels."""
    P_bl = ue_to_bl(pts_ue)
    Nu, Nv, _ = P_bl.shape
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    crease_layer = bm.edges.layers.float.new("crease_edge")

    verts = [[bm.verts.new(tuple(P_bl[i, j])) for j in range(Nv)] for i in range(Nu)]
    bm.verts.ensure_lookup_table()

    u_end = Nu if wrap_u else Nu - 1
    faces = []
    for i in range(u_end):
        i2 = (i + 1) % Nu
        for j in range(Nv - 1):
            try:
                f = bm.faces.new((verts[i][j], verts[i2][j], verts[i2][j + 1], verts[i][j + 1]))
                faces.append((f, i, i2, j, j + 1))
            except ValueError:
                pass

    # Assign clean UVs
    for f, i, i2, j, j2 in faces:
        coords = [(i, j), (i2, j), (i2, j2), (i, j2)]
        for loop, (iu, jv) in zip(f.loops, coords):
            if uv_grid is not None:
                loop[uv_layer].uv = (float(uv_grid[iu % Nu, jv, 0]), float(uv_grid[iu % Nu, jv, 1]))
            else:
                loop[uv_layer].uv = (iu / max(Nu - 1, 1), jv / max(Nv - 1, 1))

    bm.edges.ensure_lookup_table()
    # Apply crisp SubD edge creases on Gothic median ridges & borders
    cu_set = {int(c) % Nu for c in crease_u}
    cv_set = {int(c) for c in crease_v}
    for e in bm.edges:
        if e.is_boundary:
            e[crease_layer] = 0.72
    for c_idx in cu_set:
        for j in range(Nv - 1):
            e = bm.edges.get((verts[c_idx][j], verts[c_idx][j + 1]))
            if e is not None:
                e[crease_layer] = crease_val
    for c_idx in cv_set:
        if 0 <= c_idx < Nv:
            for i in range(u_end):
                i2 = (i + 1) % Nu
                e = bm.edges.get((verts[i][c_idx], verts[i2][c_idx]))
                if e is not None:
                    e[crease_layer] = crease_val

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Verify face normals align with ref_outward_ue if supplied
    if ref_outward_ue is not None and len(bm.faces) > 0:
        ref_bl = ue_dir_to_bl(ref_outward_ue)
        dots = []
        for f, i, i2, j, j2 in faces[:: max(1, len(faces) // 64)]:
            f.normal_update()
            rn = ref_bl[i, j]
            dots.append(f.normal.x * rn[0] + f.normal.y * rn[1] + f.normal.z * rn[2])
        if dots and float(np.median(dots)) < 0.0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    eff_sub = min(subsurf, 1) if (Nu * Nv >= 320) else subsurf
    return finalize_hp_object(
        obj, mat_name, col,
        solidify_mm=solidify_mm, solidify_offset=solidify_offset,
        subsurf=eff_sub, bevel_mm=bevel_mm,
    )


def create_bronze_trim_band(
    name: str,
    curve_ue: np.ndarray,
    normal_ue: np.ndarray,
    col,
    width_cm: float = 0.85,
    thick_cm: float = 0.24,
    mat_name: str = "HP_AntiqueBronze",
    closed: bool = False,
    rivet_count: int = 0,
    rivet_r_cm: float = 0.22,
    rivet_mat: str = "HP_AntiqueBronze",
):
    """Build an authentic flat beveled hammered antique-bronze armor border band (as seen on V3 Gauntlets,
    Pauldrons, Helmet Brow & Plackart) — optionally studded with 3D dome-head rivets!"""
    C = np.asarray(curve_ue, dtype=np.float64)
    N = unit(np.asarray(normal_ue, dtype=np.float64))
    m = len(C)
    if closed:
        T = unit(np.roll(C, -1, axis=0) - np.roll(C, 1, axis=0))
    else:
        T = np.zeros_like(C)
        T[1:-1] = C[2:] - C[:-2]
        T[0] = C[1] - C[0]
        T[-1] = C[-1] - C[-2]
        T = unit(T)
    S = unit(np.cross(N, T))
    hw = 0.5 * width_cm
    # 5-point chamfered cross-section profile across width so SubD + Bevel produces crisp forged bevel edges!
    s_offs = np.array([-hw, -hw * 0.72, 0.0, hw * 0.72, hw])
    n_offs = np.array([0.02, thick_cm, thick_cm * 1.12, thick_cm, 0.02])
    grid = np.zeros((m, 5, 3), dtype=np.float64)
    n_grid = np.zeros((m, 5, 3), dtype=np.float64)
    for j in range(5):
        grid[:, j, :] = C + S * s_offs[j] + N * n_offs[j]
        n_grid[:, j, :] = N
    obj = create_grid_surface(
        name, grid, col, mat_name=mat_name, wrap_u=closed,
        crease_v=(1, 3), crease_val=0.65,
        solidify_mm=1.6, solidify_offset=-1.0, subsurf=1, bevel_mm=0.0,
        ref_outward_ue=n_grid,
    )
    if rivet_count > 0:
        idxs = np.linspace(0.08 if not closed else 0.0, 0.92 if not closed else 1.0 - 1.0 / rivet_count, rivet_count)
        rv_pts, rv_nrms = [], []
        for u in idxs:
            fi = u * (m - 1)
            i0 = int(min(math.floor(fi), m - 2))
            w = fi - i0
            p = C[i0] * (1.0 - w) + C[i0 + 1] * w
            n = unit(N[i0] * (1.0 - w) + N[i0 + 1] * w)
            rv_pts.append(p + n * (thick_cm * 1.02))
            rv_nrms.append(n)
        add_rivet_batch(f"{name}_Rivets", rv_pts, rv_nrms, col, radius_cm=rivet_r_cm, height_cm=rivet_r_cm * 0.62, mat_name=rivet_mat)
    return obj


def add_rivet_batch(name: str, centers_ue, normals_ue, col, radius_cm: float = 0.22, height_cm: float = 0.14, mat_name: str = "HP_AntiqueBronze"):
    """Build ONE merged high-poly mesh of smooth dome-head forged rivets with collar washers."""
    bm = bmesh.new()
    n_seg = 12
    for c_ue, n_ue in zip(centers_ue, normals_ue):
        c = Vector(ue_to_bl(c_ue))
        n = Vector(ue_dir_to_bl(n_ue)).normalized()
        fb = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
        b1 = n.cross(fb).normalized()
        b2 = n.cross(b1).normalized()
        r = radius_cm * 0.01
        h = height_cm * 0.01
        # Washer ring -> dome shoulder -> dome cap -> apex
        prof = [
            (r * 1.15, -h * 0.25),
            (r * 1.12, h * 0.12),
            (r * 0.92, h * 0.35),
            (r * 0.62, h * 0.80),
            (r * 0.28, h * 0.96),
        ]
        rings = []
        for rv, hv in prof:
            ring = []
            for k in range(n_seg):
                a = 2.0 * math.pi * k / n_seg
                pt = c + n * hv + (b1 * math.cos(a) + b2 * math.sin(a)) * rv
                ring.append(bm.verts.new(pt))
            rings.append(ring)
        apex = bm.verts.new(c + n * h)
        for ri in range(len(rings) - 1):
            r0, r1 = rings[ri], rings[ri + 1]
            for k in range(n_seg):
                k2 = (k + 1) % n_seg
                bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
        top_r = rings[-1]
        for k in range(n_seg):
            k2 = (k + 1) % n_seg
            bm.faces.new((top_r[k], top_r[k2], apex))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    return finalize_hp_object(obj, mat_name, col, subsurf=1)


def create_tube_hp(name: str, curve_ue: np.ndarray, radii_cm, col, mat_name: str = "HP_AntiqueBronze", n_sides: int = 12, closed: bool = False, cap_ends: bool = True, subsurf: int = 1):
    C = ue_to_bl(curve_ue)
    m = len(C)
    rad = np.full(m, float(radii_cm) * 0.01) if np.ndim(radii_cm) == 0 else np.asarray(radii_cm, dtype=np.float64) * 0.01
    if closed:
        T = unit(np.roll(C, -1, axis=0) - np.roll(C, 1, axis=0))
    else:
        T = np.zeros_like(C)
        T[1:-1] = C[2:] - C[:-2]
        T[0] = C[1] - C[0]
        T[-1] = C[-1] - C[-2]
        T = unit(T)
    B1 = np.zeros_like(C)
    fb = np.array([0.0, 0.0, 1.0]) if abs(T[0, 2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    B1[0] = unit(fb - T[0] * np.dot(fb, T[0]))
    for i in range(1, m):
        v = B1[i - 1] - T[i] * np.dot(B1[i - 1], T[i])
        if np.linalg.norm(v) < 1e-5:
            fb = np.array([0.0, 0.0, 1.0]) if abs(T[i, 2]) < 0.9 else np.array([1.0, 0.0, 0.0])
            v = fb - T[i] * np.dot(fb, T[i])
        B1[i] = unit(v)
    B2 = unit(np.cross(T, B1))

    bm = bmesh.new()
    rings = []
    for i in range(m):
        ring = []
        for j in range(n_sides):
            a = 2.0 * math.pi * j / n_sides
            p = C[i] + rad[i] * (math.cos(a) * B1[i] + math.sin(a) * B2[i])
            ring.append(bm.verts.new(tuple(p)))
        rings.append(ring)
    end = m if closed else m - 1
    for i in range(end):
        r0, r1 = rings[i], rings[(i + 1) % m]
        for j in range(n_sides):
            j2 = (j + 1) % n_sides
            bm.faces.new((r0[j], r1[j], r1[j2], r0[j2]))
    if cap_ends and not closed:
        c0 = bm.verts.new(tuple(C[0]))
        c1 = bm.verts.new(tuple(C[-1]))
        for j in range(n_sides):
            j2 = (j + 1) % n_sides
            bm.faces.new((rings[0][j2], rings[0][j], c0))
            bm.faces.new((rings[-1][j], rings[-1][j2], c1))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    return finalize_hp_object(obj, mat_name, col, subsurf=subsurf)


def create_leather_strap_hp(
    name: str,
    curve_ue: np.ndarray,
    normal_ue: np.ndarray,
    col,
    width_cm: float = 1.6,
    thick_cm: float = 0.28,
    closed: bool = False,
    buckle_at: float | None = 0.5,
    strap_mat: str = "HP_DarkLeather",
    buckle_mat: str = "HP_AntiqueBronze",
):
    """Build a thick beveled stitched leather strap + sculpted 3D chamfered bronze prong-buckle & leather keeper loop."""
    C = np.asarray(curve_ue, dtype=np.float64)
    N = unit(np.asarray(normal_ue, dtype=np.float64))
    m = len(C)
    if closed:
        T = unit(np.roll(C, -1, axis=0) - np.roll(C, 1, axis=0))
    else:
        T = np.zeros_like(C)
        T[1:-1] = C[2:] - C[:-2]
        T[0] = C[1] - C[0]
        T[-1] = C[-1] - C[-2]
        T = unit(T)
    S = unit(np.cross(N, T))
    hw = 0.5 * width_cm
    grid = np.stack([C + N * (thick_cm * 0.15) - S * hw, C + N * (thick_cm * 0.22), C + N * (thick_cm * 0.15) + S * hw], axis=1)
    n_grid = np.stack([N, N, N], axis=1)
    strap = create_grid_surface(
        name, grid, col, mat_name=strap_mat, wrap_u=closed,
        solidify_mm=thick_cm * 10.0, solidify_offset=1.0, subsurf=1, bevel_mm=0.75,
        ref_outward_ue=n_grid,
    )
    if buckle_at is not None:
        bi = int(np.clip(round(buckle_at * (m - 1)), 0, m - 1))
        bc = C[bi] + N[bi] * (thick_cm * 1.18)
        bt, bs, bn = T[bi], S[bi], N[bi]
        create_rect_buckle_hp(f"{name}_Buckle", bc, bn, bt, col, length_cm=width_cm * 1.25, width_cm=width_cm * 1.38, bar_r_cm=max(0.18, width_cm * 0.11), mat_name=buckle_mat)
        # Leather keeper loop beside buckle!
        kp_i = (bi + 2) % m if closed else min(m - 1, bi + 1)
        kc = C[kp_i] + N[kp_i] * (thick_cm * 0.65)
        kt, ks, kn = T[kp_i], S[kp_i], N[kp_i]
        kloop = np.array([
            kc - ks * (hw + 0.18) - kn * 0.25,
            kc - ks * (hw + 0.18) + kn * (thick_cm * 0.85),
            kc + ks * (hw + 0.18) + kn * (thick_cm * 0.85),
            kc + ks * (hw + 0.18) - kn * 0.25,
        ])
        create_tube_hp(f"{name}_Keeper", kloop, max(0.22, width_cm * 0.14), col, mat_name=strap_mat, n_sides=8, closed=True, subsurf=1)
    return strap


def create_rect_buckle_hp(name: str, center_ue, normal_ue, along_ue, col, length_cm: float = 2.2, width_cm: float = 2.6, bar_r_cm: float = 0.22, mat_name: str = "HP_AntiqueBronze"):
    """Build a crisp forged 3D rectangular antique-bronze armor buckle with beveled corners, crossbar & tongue pin."""
    c = np.asarray(center_ue, dtype=np.float64)
    n = unit(normal_ue)
    t = unit(np.asarray(along_ue, dtype=np.float64) - n * float(np.dot(along_ue, n)))
    s = unit(np.cross(n, t))
    hl, hw = 0.5 * length_cm, 0.5 * width_cm
    corners = [c - hl * t - hw * s, c + hl * t - hw * s, c + hl * t + hw * s, c - hl * t + hw * s]
    loop = []
    for k in range(4):
        a, b = corners[k], corners[(k + 1) % 4]
        loop.append(a * 0.82 + b * 0.18)
        loop.append(a * 0.50 + b * 0.50)
        loop.append(a * 0.18 + b * 0.82)
    create_tube_hp(f"{name}_Frame", np.asarray(loop), bar_r_cm, col, mat_name=mat_name, n_sides=10, closed=True, subsurf=1)
    create_tube_hp(f"{name}_Bar", np.array([c - hw * s, c + hw * s]), bar_r_cm * 0.78, col, mat_name=mat_name, n_sides=8, closed=False, subsurf=1)
    create_tube_hp(f"{name}_Pin", np.array([c + 0.15 * bar_r_cm * n, c + hl * 0.98 * t + 0.55 * bar_r_cm * n]), bar_r_cm * 0.62, col, mat_name=mat_name, n_sides=8, closed=False, subsurf=1)


def create_3d_chainmail_surface(
    name: str,
    pts_ue: np.ndarray,
    nrm_ue: np.ndarray,
    col,
    ring_radius_cm: float = 0.44,
    wire_radius_cm: float = 0.115,
    spacing_u_cm: float = 0.66,
    spacing_v_cm: float = 0.56,
    wrap_u: bool = True,
    mat_name: str = "HP_DarkMaille",
    backing_mat: str = "HP_MailleBacking",
):
    """Build GENUINE 3D interlocking 4-in-1 European riveted steel chainmail rings directly over an armor surface
    (plus a dark shadowed under-cloth backing sheet so zero skin ever peeks through)!
    Casts REAL physical inter-ring shadows in Cycles RTX just like V3 Helmet & Chest Close-Ups!"""
    P_bl = ue_to_bl(pts_ue)
    N_bl = ue_dir_to_bl(nrm_ue)
    Nu, Nv, _ = P_bl.shape

    # 1. Dark shadowed inner backing cloth offset slightly inward (-2.2 mm)
    P_back = pts_ue - unit(nrm_ue) * 0.24
    create_grid_surface(
        f"{name}_Back", P_back, col, mat_name=backing_mat, wrap_u=wrap_u,
        solidify_mm=1.2, solidify_offset=-1.0, subsurf=1, bevel_mm=0.0, ref_outward_ue=nrm_ue,
    )

    # 2. Measure true surface arc length along U and V to place rings at physical millimeter spacing!
    u_len_cm = float(np.mean(np.sum(np.linalg.norm(np.diff(pts_ue, axis=0), axis=-1), axis=0)))
    if wrap_u:
        u_len_cm += float(np.mean(np.linalg.norm(pts_ue[0] - pts_ue[-1], axis=-1)))
    v_len_cm = float(np.mean(np.sum(np.linalg.norm(np.diff(pts_ue, axis=1), axis=-1), axis=1)))
    n_cols = max(8, int(round(u_len_cm / spacing_u_cm)))
    n_rows = max(4, int(round(v_len_cm / spacing_v_cm)))

    # Bilinear sampler on (P_bl, N_bl)
    def sample_frame(fu, fv):
        u_max = float(Nu) if wrap_u else float(Nu - 1)
        uu = (fu * u_max) % Nu if wrap_u else np.clip(fu * (Nu - 1), 0.0, Nu - 1.0001)
        vv = np.clip(fv * (Nv - 1), 0.0, Nv - 1.0001)
        i0, j0 = int(math.floor(uu)) % Nu, int(math.floor(vv))
        i1 = (i0 + 1) % Nu if wrap_u else min(i0 + 1, Nu - 1)
        j1 = min(j0 + 1, Nv - 1)
        wu, wv = uu - math.floor(uu), vv - math.floor(vv)
        p = (P_bl[i0, j0] * (1 - wu) + P_bl[i1, j0] * wu) * (1 - wv) + (P_bl[i0, j1] * (1 - wu) + P_bl[i1, j1] * wu) * wv
        n = (N_bl[i0, j0] * (1 - wu) + N_bl[i1, j0] * wu) * (1 - wv) + (N_bl[i0, j1] * (1 - wu) + N_bl[i1, j1] * wu) * wv
        n = n / max(np.linalg.norm(n), 1e-8)
        tu = P_bl[i1, j0] - P_bl[i0, j0]
        tu = tu - n * np.dot(tu, n)
        if np.linalg.norm(tu) < 1e-6:
            tu = np.cross(n, np.array([0.0, 0.0, 1.0]))
        tu = tu / max(np.linalg.norm(tu), 1e-8)
        tv = np.cross(n, tu)
        tv = tv / max(np.linalg.norm(tv), 1e-8)
        return p, n, tu, tv

    # Precompute canonical torus ring template (8 major x 4 minor = 32 quads per ring -> ultra-fast RTX Cycles + crisp 3D shadow!)
    n_maj, n_min = 8, 4
    R_m = ring_radius_cm * 0.01
    r_w = wire_radius_cm * 0.01
    ang_maj = np.linspace(0.0, 2.0 * np.pi, n_maj, endpoint=False)
    ang_min = np.linspace(0.0, 2.0 * np.pi, n_min, endpoint=False)
    AM, AN = np.meshgrid(ang_maj, ang_min, indexing="ij")
    # Ring lies in local (tu, tv) plane with normal along n
    loc_x = (R_m + r_w * np.cos(AN)) * np.cos(AM)
    loc_y = (R_m + r_w * np.cos(AN)) * np.sin(AM)
    loc_z = r_w * np.sin(AN)
    tpl_pts = np.stack([loc_x, loc_y, loc_z], axis=-1).reshape(-1, 3)

    tpl_faces = []
    for a in range(n_maj):
        a2 = (a + 1) % n_maj
        for b in range(n_min):
            b2 = (b + 1) % n_min
            tpl_faces.append((a * n_min + b, a2 * n_min + b, a2 * n_min + b2, a * n_min + b2))
    tpl_faces = np.asarray(tpl_faces, dtype=np.int32)
    n_tv = len(tpl_pts)

    all_v = []
    all_f = []
    v_off = 0
    for row in range(n_rows):
        fv = (row + 0.5) / n_rows
        stagger = 0.5 if (row % 2 == 1) else 0.0
        tilt_rad = math.radians(28.0 if (row % 2 == 0) else -28.0)
        ct, st = math.cos(tilt_rad), math.sin(tilt_rad)
        for col_i in range(n_cols):
            fu = (col_i + stagger + (0.0 if wrap_u else 0.5)) / n_cols
            if not wrap_u and (fu < 0.02 or fu > 0.98):
                continue
            p, n, tu, tv = sample_frame(fu % 1.0 if wrap_u else fu, fv)
            # Tilt each alternating row +/-28 deg around tv so rings physically interlock in 4-in-1 European weave!
            u_tilted = tu * ct + n * st
            n_tilted = -tu * st + n * ct
            rot_M = np.stack([u_tilted, tv, n_tilted], axis=0)  # (3, 3)
            pts_ring = p + tpl_pts @ rot_M
            all_v.append(pts_ring)
            all_f.append(tpl_faces + v_off)
            v_off += n_tv

    verts_np = np.vstack(all_v).astype(np.float32)
    faces_np = np.vstack(all_f).astype(np.int32)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts_np.tolist(), [], faces_np.tolist())
    me.update()
    set_smooth_all(me)
    obj = bpy.data.objects.new(name, me)
    link_obj(obj, col)
    assign_mat(obj, mat_name)
    return obj


def create_organic_feather_hp(
    name: str,
    spine_ue: np.ndarray,
    lat_ue: np.ndarray,
    nrm_ue: np.ndarray,
    half_width_cm: float,
    col,
    mat_name: str = "HP_GreyPlume",
    seed: int = 0,
):
    """Build ONE lush, jagged-notched, finely feathered 3D ostrich/horsehair plume feather:
      - Deeply parted diagonal wind-notches cut right into the vane edges (real wispy feather barb tufts, ZERO plastic ribbons!)
      - Raised tapered central rachis quill + sweeping natural V-camber + multi-frequency diagonal barb relief!
    Matched 1:1 to Concept_V3.jpg Helmet Close-Up & Turnaround_V3.jpg Side/Back!"""
    rng = np.random.default_rng(seed)
    S_ue = np.asarray(spine_ue, dtype=np.float64)
    L_ue = unit(np.asarray(lat_ue, dtype=np.float64))
    N_ue = unit(np.asarray(nrm_ue, dtype=np.float64))
    M = len(S_ue)

    # High-res feather mesh (Nu=11 across vane, Nv=64 root->wispy tip) for silky smooth organic curved feather slits (ZERO mechanical sawtooth!)
    Nu = 11
    Nv = 64
    t_old = np.linspace(0.0, 1.0, M)
    t_new = np.linspace(0.0, 1.0, Nv)
    S = np.stack([np.interp(t_new, t_old, S_ue[:, k]) for k in range(3)], axis=-1)
    L = unit(np.stack([np.interp(t_new, t_old, L_ue[:, k]) for k in range(3)], axis=-1))
    N = unit(np.stack([np.interp(t_new, t_old, N_ue[:, k]) for k in range(3)], axis=-1))

    u_w = np.linspace(-1.0, 1.0, Nu)
    UW, VW = np.meshgrid(u_w, t_new, indexing="ij")

    # Graceful tapered plume silhouette: narrow quill root -> lush sweeping feathered mid-vane -> soft wispy needle tip!
    w_base = np.maximum(0.06, half_width_cm * (np.sin(np.pi * (VW ** 0.62)) ** 0.78) * (1.0 - 0.14 * VW) + 0.12 * (1.0 - VW))

    # Organic asymmetric wind-parted feather vane splits (5-6 smooth natural splits per side, ZERO uniform pinking-shear zigzag!)
    notch_l = np.ones(Nv)
    notch_r = np.ones(Nv)
    for side_n in (0, 1):
        arr = notch_l if side_n == 0 else notch_r
        for _ in range(5):
            pos_n = float(rng.uniform(0.18, 0.88))
            dep_n = float(rng.uniform(0.32, 0.68))
            wid_n = float(rng.uniform(0.022, 0.042))
            arr *= (1.0 - dep_n * np.exp(-(((t_new - pos_n) / wid_n) ** 2)))
        # Gentle organic non-periodic edge undulation (NOT high-frequency regular sawtooth!)
        ph1, ph2 = float(rng.uniform(0.0, 6.28)), float(rng.uniform(0.0, 6.28))
        arr *= (0.92 + 0.05 * np.sin(t_new * 11.0 * np.pi + ph1) + 0.03 * np.sin(t_new * 19.0 * np.pi + ph2))

    notch_grid = np.where(UW >= 0.0, notch_r[None, :], notch_l[None, :])
    w_eff = w_base * (1.0 - (1.0 - notch_grid) * (np.abs(UW) ** 1.35))

    # Diagonal swept barb rake: outer feather barbs flow smoothly backward toward the tip!
    tang = np.zeros_like(S)
    tang[1:-1] = S[2:] - S[:-2]
    tang[0] = S[1] - S[0]
    tang[-1] = S[-1] - S[-2]
    tang = unit(tang)
    barb_sweep = 0.78 * (np.abs(UW) ** 1.30) * w_eff * (0.35 + 0.65 * VW)

    # Central tapered rachis quill + sweeping V-camber + subtle fine diagonal barb micro-wave!
    rachis_bump = 0.15 * np.exp(-((UW / 0.12) ** 2)) * (1.0 - 0.82 * VW)
    camber = -0.36 * (UW ** 2) * w_eff
    barb_ripple = 0.05 * np.sin((VW * 24.0 - np.abs(UW) * 5.0) * math.pi + seed * 0.7) * (np.abs(UW) ** 0.8) * (1.0 - 0.35 * VW)

    pts_f = (
        S[None, :, :]
        + (UW * w_eff)[..., None] * L[None, :, :]
        + barb_sweep[..., None] * tang[None, :, :]
        + (camber + rachis_bump + barb_ripple)[..., None] * N[None, :, :]
    )
    nrm_f = np.broadcast_to(N[None, :, :], pts_f.shape).copy()
    uv_f = np.stack([(UW + 1.0) * 0.5, VW], axis=-1)
    return create_grid_surface(
        name, pts_f, col, mat_name=mat_name, wrap_u=False,
        uv_grid=uv_f, solidify_mm=0.36, solidify_offset=0.0, subsurf=1, bevel_mm=0.0, ref_outward_ue=nrm_f,
    )


def load_jason_anatomy():
    """Load exact SK_Jason_Base torso, pants, boots, gloves & bone coordinates."""
    shirt = json.loads((DONOR_SET / "PatrolShirtR2/World/shirt_Jason.json").read_bytes())
    pants = json.loads((DONOR_SET / "FieldTrousersR2/Authored/pants_boot_Jason.json").read_bytes())
    boots = json.loads((DONOR_SET / "RidgeBootsR2/Authored/boots_Jason.json").read_bytes())
    gloves = json.loads((DONOR_SET / "CoyoteGlovesR2/Authored/gloves_Jason.json").read_bytes())
    bmap = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in shirt["bones"]}
    return {"shirt": shirt, "pants": pants, "boots": boots, "gloves": gloves, "bones": bmap}


class TorsoEnvHP:
    """Smooth symmetric harmonic torso surface fitted strictly to SK_Jason_Base torso."""
    def __init__(self, shirt_d):
        pts = np.asarray(shirt_d["positions"], dtype=np.float64)
        tris = np.asarray(shirt_d["triangles"], dtype=np.int32)
        tms = np.asarray(shirt_d["triangle_materials"], dtype=np.int32)
        slots = shirt_d["material_slots"]
        j_idx = slots.index("PS_Jersey")
        tp = pts[np.unique(tris[tms == j_idx])]
        tp = tp[np.abs(tp[:, 0]) < 16.8]
        self.y_ctr = float(np.median(tp[:, 1]))
        self.z_min = float(np.percentile(tp[:, 2], 1.0))
        self.z_max = float(np.percentile(tp[:, 2], 99.0))
        nz, na = 56, 64
        self.z_grid = np.linspace(self.z_min, self.z_max, nz)
        self.a_grid = np.linspace(-np.pi, np.pi, na, endpoint=False)
        R_tab = np.full((nz, na), np.nan, dtype=np.float64)
        dx, dy = tp[:, 0], tp[:, 1] - self.y_ctr
        az_v, r_v, z_v = np.arctan2(dx, dy), np.sqrt(dx * dx + dy * dy), tp[:, 2]
        dz = (self.z_grid[-1] - self.z_grid[0]) / max(nz - 1, 1)
        da = 2.0 * np.pi / na
        for i, zg in enumerate(self.z_grid):
            mz = np.abs(z_v - zg) <= max(dz * 1.4, 1.0)
            if not np.any(mz):
                continue
            azs, rs = az_v[mz], r_v[mz]
            for j, ag in enumerate(self.a_grid):
                d = np.abs(((azs - ag + np.pi) % (2.0 * np.pi)) - np.pi)
                ma = d <= da * 1.35
                if np.any(ma):
                    R_tab[i, j] = float(np.percentile(rs[ma], 97.5))
        for i in range(nz):
            ok = np.isfinite(R_tab[i])
            if np.any(ok) and not np.all(ok):
                idx = np.flatnonzero(ok)
                R_tab[i] = np.interp(self.a_grid, self.a_grid[idx], R_tab[i, idx], period=2.0 * np.pi)
        for j in range(na):
            ok = np.isfinite(R_tab[:, j])
            if np.any(ok) and not np.all(ok):
                idx = np.flatnonzero(ok)
                R_tab[:, j] = np.interp(self.z_grid, self.z_grid[idx], R_tab[idx, j])
        R_mir = np.zeros_like(R_tab)
        for j, ag in enumerate(self.a_grid):
            j_opp = int(round((((-ag) + np.pi) / (2.0 * np.pi)) * na)) % na
            R_mir[:, j] = np.maximum(R_tab[:, j], R_tab[:, j_opp])
        basis = np.stack([np.cos(k * self.a_grid) for k in range(5)], axis=1)
        coeffs, _, _, _ = np.linalg.lstsq(basis, R_mir.T, rcond=None)
        R_harm = (basis @ coeffs).T
        resid = np.maximum(R_mir - R_harm, 0.0)
        R_harm += np.percentile(resid, 90.0, axis=1, keepdims=True) * 0.80
        self.R_tab = np.clip(gauss1d(R_harm, sigma=2.6, axis=0, mode="nearest"), 7.8, 21.5)

    def sample_r(self, z, az):
        z_arr = np.asarray(z, dtype=np.float64)
        a_arr = ((np.asarray(az, dtype=np.float64) + np.pi) % (2.0 * np.pi)) - np.pi
        nz, na = self.R_tab.shape
        fz = np.clip((z_arr - self.z_grid[0]) / max(self.z_grid[-1] - self.z_grid[0], 1e-6) * (nz - 1), 0.0, nz - 1.0001)
        fa = ((a_arr + np.pi) / (2.0 * np.pi) * na) % na
        i0, j0 = np.floor(fz).astype(np.int32), np.floor(fa).astype(np.int32) % na
        i1, j1 = np.minimum(i0 + 1, nz - 1), (j0 + 1) % na
        wz, wa = fz - i0, fa - np.floor(fa)
        r0 = self.R_tab[i0, j0] * (1.0 - wa) + self.R_tab[i0, j1] * wa
        r1 = self.R_tab[i1, j0] * (1.0 - wa) + self.R_tab[i1, j1] * wa
        return r0 * (1.0 - wz) + r1 * wz

    def eval(self, z, az, clearance, bump=0.0):
        z, az = np.asarray(z, dtype=np.float64), np.asarray(az, dtype=np.float64)
        r = self.sample_r(z, az) + clearance + bump
        pts = np.stack([r * np.sin(az), self.y_ctr + r * np.cos(az), z], axis=-1)
        nrm = unit(np.stack([np.sin(az), np.cos(az), np.zeros_like(az)], axis=-1))
        return pts, nrm
