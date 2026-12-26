r"""PHANTOM-SL Model R1 — Fit Baked 4K Hero Grip to ALL 12 FPSGAME Firearms + Baked QA & Studio Icon Render (Blender 5.1).

Storage Rules (WORKFLOW.md §4.1):
  - Script (D):   D:\FPS3D\FPSGAME\Tools\Weapons\PhantomRearGripV2_20261224\fit_phantom_all12_blender.py
  - Master .blend, .bin exports, manifest, IconsRaw (F):
      F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PhantomRearGripV2_20261224\Model_R1\
  - Baked QA PNGs (D):
      D:\FPS3D\FPSGAME\Work\PhantomRearGripV2_20261224\Model_R1\QA\

Zero destructive decimation; preserves 100% MikkTSpace custom split normals across planar bisect cuts
and transforms normals analytically via (J^-1)^T inverse-transpose Jacobian (including AKM 2026-12-23 right-hand rake!).
"""
import json, math, sys, time
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

t0 = time.time()
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from build_phantom_concept_r2 import palm_half_width_r2

WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\PhantomRearGripV2_20261224\Model_R1")
QA_DIR    = WORK_ROOT / "QA"
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PhantomRearGripV2_20261224\Model_R1")
TEX_DIR   = PROD_ROOT / "Textures"
MESH_DIR  = PROD_ROOT / "Meshes"
ICON_DIR  = PROD_ROOT / "IconsRaw"
for d in (QA_DIR, MESH_DIR, ICON_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Hero anatomical constants (UE cm, +X=Left, +Y=Forward, +Z=Up) — 1:1 synced with M4A1 Hero & all 12 firearms!
HERO_FRONT_Y = 3.063
HERO_SHELF_Z = 1.920
CAP_UV       = (0.02, 0.02)  # Slot 1 uses standalone dark matte anodized shader (M_PhantomSL_Hardware)


def build_cycles_baked_materials():
    """Pure 4K Baked PBR Cycles shader (zero procedural cheats!) + dark matte hardware collar shader."""
    m_pbr = bpy.data.materials.new("M_PhantomSL_PBR")
    m_pbr.use_nodes = True
    nt = m_pbr.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def tnode(ch, is_srgb=False):
        im = bpy.data.images.load(str(TEX_DIR / f"T_PhantomSL_{ch}_4K.png"), check_existing=True)
        im.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = im
        return tn

    t_bc  = tnode("BaseColor", True)
    t_ao  = tnode("AO", False)
    t_rgh = tnode("Roughness", False)
    t_met = tnode("Metallic", False)
    t_nrm = tnode("NormalGL", False)

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.72
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs[6])
    nt.links.new(t_ao.outputs["Color"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(t_rgh.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(t_met.outputs["Color"], bsdf.inputs["Metallic"])

    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.0
    nt.links.new(t_nrm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    m_hw = bpy.data.materials.new("M_PhantomSL_Hardware")
    m_hw.use_nodes = True
    bsdf2 = m_hw.node_tree.nodes.get("Principled BSDF")
    bsdf2.inputs["Base Color"].default_value = (0.040, 0.042, 0.046, 1.0)
    bsdf2.inputs["Metallic"].default_value = 0.76
    bsdf2.inputs["Roughness"].default_value = 0.36

    return [m_pbr, m_hw]


def load_baked_hero_arrays():
    """Load baked LowPoly Hero arrays (`low.npz` + `mikk.npz` + `uv.npy`) in Blender meters."""
    d  = np.load(WORK_ROOT / "low.npz")
    mk = np.load(WORK_ROOT / "mikk.npz")
    uv = np.load(WORK_ROOT / "uv.npy")
    p_m = d["p"].astype(np.float64) * 0.001  # Blender mm -> Blender meters
    f   = d["f"].astype(np.int32)
    n   = mk["n"].astype(np.float64)         # (T, 3, 3) Blender space custom normals
    return p_m, f, n, uv.astype(np.float64)


def build_hero_mesh_object(name: str, p_m, f, n_b, uv_bl, mats):
    """Create clean single-mesh Blender object with exact MikkTSpace custom split normals & 4K UV0."""
    me = bpy.data.meshes.new(name)
    me.from_pydata(p_m.tolist(), [], f.tolist())
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", [0] * len(f))
    me.polygons.foreach_set("use_smooth", [True] * len(f))

    uv0 = me.uv_layers.new(name="UVMap")
    uv0.data.foreach_set("uv", np.ascontiguousarray(uv_bl, dtype=np.float32).ravel())
    uv1 = me.uv_layers.new(name="UVMap_Aux")
    uv1.data.foreach_set("uv", np.ascontiguousarray(uv_bl, dtype=np.float32).ravel())

    n_flat = n_b.reshape(-1, 3)
    lens = np.maximum(np.linalg.norm(n_flat, axis=1, keepdims=True), 1e-8)
    n_flat = (n_flat / lens).astype(np.float32)
    me.update()
    me.normals_split_custom_set(n_flat.tolist())
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def slice_and_cap_bmesh(ob, plane_co_ue, plane_no_ue, cap_mat_idx: int = 1):
    """Exact planar bisect in UE cm space while preserving 100% MikkTSpace custom split normals & UV0!"""
    me = ob.data
    me.calc_loop_triangles()
    orig_normals = [Vector(n.vector).normalized() for n in me.corner_normals]

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    lnx = bm.loops.layers.float.new("cnx")
    lny = bm.loops.layers.float.new("cny")
    lnz = bm.loops.layers.float.new("cnz")
    uv0_l = bm.loops.layers.uv[0]
    uv1_l = bm.loops.layers.uv[1] if len(bm.loops.layers.uv) > 1 else None

    li = 0
    for f in bm.faces:
        for lp in f.loops:
            n = orig_normals[li]
            lp[lnx], lp[lny], lp[lnz] = n.x, n.y, n.z
            li += 1

    p_co = Vector((plane_co_ue[0] * 0.01, -plane_co_ue[1] * 0.01, plane_co_ue[2] * 0.01))
    p_no = Vector((plane_no_ue[0], -plane_no_ue[1], plane_no_ue[2])).normalized()

    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    res = bmesh.ops.bisect_plane(
        bm, geom=geom, dist=1e-6, plane_co=p_co, plane_no=p_no,
        use_snap_center=False, clear_outer=True, clear_inner=False,
    )

    cut_edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    if cut_edges:
        fill_res = bmesh.ops.triangle_fill(bm, edges=cut_edges, use_beauty=True, use_dissolve=False)
        for g in fill_res.get("geom", []):
            if isinstance(g, bmesh.types.BMFace):
                g.material_index = cap_mat_idx
                g.smooth = False
                if g.normal.dot(p_no) < 0.0:
                    g.normal_flip()
                fn = p_no.normalized()
                for lp in g.loops:
                    lp[lnx], lp[lny], lp[lnz] = fn.x, fn.y, fn.z
                    lp[uv0_l].uv = CAP_UV
                    if uv1_l is not None:
                        lp[uv1_l].uv = CAP_UV

    ngons = [f for f in bm.faces if len(f.verts) > 3]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")

    bm.faces.ensure_lookup_table()
    out_normals = []
    for f in bm.faces:
        f.smooth = True
        for lp in f.loops:
            v = Vector((lp[lnx], lp[lny], lp[lnz]))
            if v.length < 1e-5:
                v = f.normal.copy()
            v.normalize()
            out_normals.append(v)

    bm.loops.layers.float.remove(lnx)
    bm.loops.layers.float.remove(lny)
    bm.loops.layers.float.remove(lnz)
    bm.to_mesh(me)
    bm.free()

    me.update()
    me.normals_split_custom_set(out_normals)


def append_flattop_flange_collar_hero(ob, mat_idx: int = 1):
    """Append Concept R2's chamfered 45° CNC Flat-Top Mounting Flange Collar (`Z = +16.4..+19.20 mm` in Hero space)
    BEFORE per-weapon transform so it scales, cants & transforms identically with the grip!"""
    me = ob.data
    me.calc_loop_triangles()
    orig_normals = [Vector(n.vector).normalized() for n in me.corner_normals]

    bm_c = bmesh.new()
    tiers = [
        (16.20, 0.05, 0.20),
        (17.10, 0.52, 0.50),
        (18.65, 0.52, 0.50),
        (19.20, 0.22, 0.25),
    ]
    n_arc = 28
    rings = []
    for (z, dx_add, dy_add) in tiers:
        y_min = -16.3 - dy_add
        y_max =  31.0 + dy_add
        cy = 0.5 * (y_min + y_max)
        ry = 0.5 * (y_max - y_min)
        ring = []
        for k in range(n_arc):
            ang = 2.0 * math.pi * k / n_arc
            s_val = math.sin(ang); c_val = math.cos(ang)
            py = cy + math.copysign(ry * (abs(c_val) ** 0.72), c_val)
            hw = palm_half_width_r2(py, 18.8) + dx_add
            px = math.copysign(hw * (abs(s_val) ** 0.58), s_val)
            ring.append(bm_c.verts.new((px * 0.001, -py * 0.001, z * 0.001)))
        rings.append(ring)

    for r0, r1 in zip(rings[:-1], rings[1:]):
        for k in range(n_arc):
            kn = (k + 1) % n_arc
            f = bm_c.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.material_index = mat_idx
    fb = bm_c.faces.new(tuple(reversed(rings[0]))); fb.material_index = mat_idx
    ft = bm_c.faces.new(tuple(rings[-1]));          ft.material_index = mat_idx

    bmesh.ops.recalc_face_normals(bm_c, faces=list(bm_c.faces))
    bmesh.ops.triangulate(bm_c, faces=list(bm_c.faces), quad_method="BEAUTY", ngon_method="BEAUTY")
    bm_c.faces.ensure_lookup_table()
    collar_normals = []
    for f in bm_c.faces:
        fn = f.normal.normalized()
        for _ in f.loops:
            collar_normals.append(fn.copy())

    bm_main = bmesh.new()
    bm_main.from_mesh(me)
    uv0_l = bm_main.loops.layers.uv[0]
    uv1_l = bm_main.loops.layers.uv[1] if len(bm_main.loops.layers.uv) > 1 else None
    bm_c.verts.ensure_lookup_table()
    v_map = {v.index: bm_main.verts.new(v.co) for v in bm_c.verts}
    for f in bm_c.faces:
        nf = bm_main.faces.new([v_map[v.index] for v in f.verts])
        nf.material_index = mat_idx
        nf.smooth = False
        for lp in nf.loops:
            lp[uv0_l].uv = CAP_UV
            if uv1_l is not None:
                lp[uv1_l].uv = CAP_UV
    bm_c.free()
    bm_main.to_mesh(me)
    bm_main.free()

    me.update()
    me.normals_split_custom_set(orig_normals + collar_normals)


def append_beveled_collar_ue(ob, z_slices_ue: list, mat_idx: int = 1, bevel_r: float = 0.14, corner_segs: int = 3):
    """Append dark-matte CNC receiver adapter/riser collar in target weapon UE cm space."""
    me = ob.data
    me.calc_loop_triangles()
    orig_normals = [Vector(n.vector).normalized() for n in me.corner_normals]

    bm_c = bmesh.new()
    rings = []
    for (z, x0, x1, y0, y1) in z_slices_ue:
        r = min(bevel_r, 0.35 * (x1 - x0), 0.35 * (y1 - y0))
        corners = [
            (x1 - r, y0 + r, -0.5 * math.pi, 0.0),
            (x1 - r, y1 - r,  0.0,           0.5 * math.pi),
            (x0 + r, y1 - r,  0.5 * math.pi, math.pi),
            (x0 + r, y0 + r,  math.pi,       1.5 * math.pi),
        ]
        pts_ue = []
        for cx, cy, a0, a1 in corners:
            for s in range(corner_segs + 1):
                ang = a0 + (a1 - a0) * (s / corner_segs)
                pts_ue.append((cx + r * math.cos(ang), cy + r * math.sin(ang), z))
        ring = [bm_c.verts.new((px * 0.01, -py * 0.01, pz * 0.01)) for (px, py, pz) in reversed(pts_ue)]
        rings.append(ring)

    for r0, r1 in zip(rings[:-1], rings[1:]):
        n = len(r0)
        for i in range(n):
            j = (i + 1) % n
            f = bm_c.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = mat_idx
    fb = bm_c.faces.new(tuple(reversed(rings[0]))); fb.material_index = mat_idx
    ft = bm_c.faces.new(tuple(rings[-1]));          ft.material_index = mat_idx

    bmesh.ops.recalc_face_normals(bm_c, faces=list(bm_c.faces))
    bmesh.ops.triangulate(bm_c, faces=list(bm_c.faces), quad_method="BEAUTY", ngon_method="BEAUTY")
    bm_c.faces.ensure_lookup_table()
    collar_normals = []
    for f in bm_c.faces:
        fn = f.normal.normalized()
        for _ in f.loops:
            collar_normals.append(fn.copy())

    bm_main = bmesh.new()
    bm_main.from_mesh(me)
    uv0_l = bm_main.loops.layers.uv[0]
    uv1_l = bm_main.loops.layers.uv[1] if len(bm_main.loops.layers.uv) > 1 else None
    bm_c.verts.ensure_lookup_table()
    v_map = {v.index: bm_main.verts.new(v.co) for v in bm_c.verts}
    for f in bm_c.faces:
        nf = bm_main.faces.new([v_map[v.index] for v in f.verts])
        nf.material_index = mat_idx
        nf.smooth = False
        for lp in nf.loops:
            lp[uv0_l].uv = CAP_UV
            if uv1_l is not None:
                lp[uv1_l].uv = CAP_UV
    bm_c.free()
    bm_main.to_mesh(me)
    bm_main.free()

    me.update()
    me.normals_split_custom_set(orig_normals + collar_normals)


def apply_ue_transform_and_deform(ob, transform_fn):
    """Apply smooth 3D mapping `p_ue_out = transform_fn(p_ue_in)` in UE cm space with exact (J^-1)^T Jacobian normal transform!"""
    me = ob.data
    me.calc_loop_triangles()

    co_b = np.array([tuple(v.co) for v in me.vertices], dtype=np.float64)
    co_ue = np.column_stack([co_b[:, 0] * 100.0, -co_b[:, 1] * 100.0, co_b[:, 2] * 100.0])

    eps = 0.02
    p0 = transform_fn(co_ue)
    px = (transform_fn(co_ue + np.array([eps, 0.0, 0.0])) - p0) / eps
    py = (transform_fn(co_ue + np.array([0.0, eps, 0.0])) - p0) / eps
    pz = (transform_fn(co_ue + np.array([0.0, 0.0, eps])) - p0) / eps
    J = np.stack([px, py, pz], axis=2)
    dets = np.linalg.det(J)
    if np.any(dets <= 0.0):
        raise RuntimeError(f"Negative Jacobian det on {ob.name}: min={dets.min()}")
    Nmat = np.transpose(np.linalg.inv(J), (0, 2, 1))

    orig_nb = np.array([tuple(n.vector) for n in me.corner_normals], dtype=np.float64)
    orig_nue = np.column_stack([orig_nb[:, 0], -orig_nb[:, 1], orig_nb[:, 2]])

    new_nb = []
    for poly in me.polygons:
        for li, vi in zip(poly.loop_indices, poly.vertices):
            nu = Nmat[vi] @ orig_nue[li]
            ln = np.linalg.norm(nu)
            nu = (nu / ln) if ln > 1e-8 else np.array([0.0, 0.0, 1.0])
            new_nb.append(Vector((float(nu[0]), float(-nu[1]), float(nu[2]))))

    p_b = np.column_stack([p0[:, 0] * 0.01, -p0[:, 1] * 0.01, p0[:, 2] * 0.01])
    for vi, v in enumerate(me.vertices):
        v.co = (float(p_b[vi, 0]), float(p_b[vi, 1]), float(p_b[vi, 2]))

    me.update()
    me.normals_split_custom_set(new_nb)


def make_rigid_transform(target_front_y: float, target_shelf_z: float, target_x_ctr: float,
                         yaw_z_deg: float = 0.0, roll_y_deg: float = 0.0, pitch_x_deg: float = 0.0,
                         sx: float = 1.0, sy: float = 1.0, sz: float = 1.0,
                         top_taper_x: tuple = None, top_rear_y_shift: tuple = None,
                         top_front_y_shift: tuple = None):
    ay, az = HERO_FRONT_Y, HERO_SHELF_Z
    cp, sp = math.cos(math.radians(pitch_x_deg)), math.sin(math.radians(pitch_x_deg))
    cy, sy_r = math.cos(math.radians(yaw_z_deg)), math.sin(math.radians(yaw_z_deg))
    cr, sr = math.cos(math.radians(roll_y_deg)), math.sin(math.radians(roll_y_deg))

    def fn(pts: np.ndarray) -> np.ndarray:
        qx = pts[:, 0].copy()
        qy = pts[:, 1] - ay
        qz = pts[:, 2] - az
        if top_taper_x is not None:
            z0, z1, end_ratio = top_taper_x
            t = np.clip((pts[:, 2] - z0) / max(1e-5, z1 - z0), 0.0, 1.0)
            t = t * t * (3.0 - 2.0 * t)
            qx = qx * (1.0 + (end_ratio - 1.0) * t)
        if top_rear_y_shift is not None:
            z0, z1, dy_rear = top_rear_y_shift
            tz = np.clip((pts[:, 2] - z0) / max(1e-5, z1 - z0), 0.0, 1.0)
            tz = tz * tz * (3.0 - 2.0 * tz)
            tr = np.clip((1.2 - pts[:, 1]) / 2.6, 0.0, 1.0)
            tr = tr * tr * (3.0 - 2.0 * tr)
            qy = qy + dy_rear * tz * tr
        if top_front_y_shift is not None:
            z0, z1, dy_front = top_front_y_shift
            # Smoothly fills upper-front middle-finger undercut (Z in [z0, z1], Y > +0.5) while keeping top beak anchored!
            tz = np.clip((pts[:, 2] - z0) / max(1e-5, z1 - z0), 0.0, 1.0)
            tz = tz * tz * (3.0 - 2.0 * tz)
            # Fade gently near very top Z=1.92 so trigger-guard beak stays behind guard ear
            t_top = 1.0 - 0.65 * np.clip((pts[:, 2] - 1.10) / 0.82, 0.0, 1.0)
            tf = np.clip((pts[:, 1] - 0.2) / 1.8, 0.0, 1.0)
            tf = tf * tf * (3.0 - 2.0 * tf)
            qy = qy + dy_front * tz * t_top * tf
        qx *= sx; qy *= sy; qz *= sz
        if abs(pitch_x_deg) > 1e-6:
            ny = qy * cp - qz * sp; nz = qy * sp + qz * cp
            qy, qz = ny, nz
        if abs(yaw_z_deg) > 1e-6:
            nx = qx * cy - qy * sy_r; ny = qx * sy_r + qy * cy
            qx, qy = nx, ny
        if abs(roll_y_deg) > 1e-6:
            nx = qx * cr + qz * sr; nz = -qx * sr + qz * cr
            qx, qz = nx, nz
        return np.column_stack([qx + target_x_ctr, qy + target_front_y, qz + target_shelf_z])
    return fn


def make_akm_20261223_rake_fn(z_lock=-0.35, dy_per_cm=0.20, dy_const=0.42, y_scale=0.92, y_pivot=-5.0, x_scale=0.96):
    """Exact 2026-12-23 AKM right-hand ergonomic lower-grip rake (receiver deck Z >= -0.35 cm 100% locked!)."""
    def fn(pts: np.ndarray) -> np.ndarray:
        v = pts.copy()
        mask = v[:, 2] < z_lock
        dz = z_lock - v[mask, 2]
        ramp = np.clip(dz / 1.4, 0.0, 1.0)
        ramp = ramp * ramp * (3.0 - 2.0 * ramp)
        v[mask, 1] -= dy_per_cm * dz + dy_const * ramp
        ys = 1.0 + (y_scale - 1.0) * ramp
        v[mask, 1] = y_pivot + (v[mask, 1] - y_pivot) * ys
        xs = 1.0 + (x_scale - 1.0) * ramp
        v[mask, 0] = 0.08 + (v[mask, 0] - 0.08) * xs
        return v
    return fn


def export_ue_attachment_bin(ob, out_path: Path, slot_names: list):
    """Export StaticMesh .bin in exact UE cm coordinates with custom split normals + UE-flipped UV0/UV1 + mat_ids."""
    me = ob.data
    me.calc_loop_triangles()
    co_b = np.array([tuple(v.co) for v in me.vertices], dtype=np.float64)
    nn_b = np.array([tuple(n.vector) for n in me.corner_normals], dtype=np.float64)

    co_ue = co_b * np.array([100.0, -100.0, 100.0], dtype=np.float64)
    nn_ue = nn_b * np.array([1.0, -1.0, 1.0], dtype=np.float64)
    nn_ue = np.divide(nn_ue, np.maximum(np.linalg.norm(nn_ue, axis=1, keepdims=True), 1e-8))

    tris = np.array([tuple(f.vertices) for f in me.loop_triangles], dtype=np.int32)
    loops = np.array([tuple(f.loops) for f in me.loop_triangles], dtype=np.int32)
    mat_ids = np.array([int(f.material_index) for f in me.loop_triangles], dtype=np.int32)

    _, inv, counts = np.unique(np.sort(tris, axis=1), axis=0, return_inverse=True, return_counts=True)
    keep = counts[inv] == 1
    tris = tris[keep]; loops = loops[keep]; mat_ids = mat_ids[keep]

    uv0_raw = np.array([tuple(u.uv) for u in me.uv_layers[0].data], dtype=np.float32)
    uv0_raw[:, 1] = 1.0 - uv0_raw[:, 1]
    uv0 = uv0_raw[loops]

    uv1_raw = np.array([tuple(u.uv) for u in me.uv_layers[1].data], dtype=np.float32)
    uv1_raw[:, 1] = 1.0 - uv1_raw[:, 1]
    uv1 = uv1_raw[loops]

    head = {
        "name": ob.name,
        "file": out_path.name,
        "slots": slot_names,
        "vertices": int(len(co_ue)),
        "triangles": int(len(tris)),
        "uv_sets": 2,
        "bbox_min_cm": [round(float(x), 3) for x in co_ue.min(axis=0)],
        "bbox_max_cm": [round(float(x), 3) for x in co_ue.max(axis=0)],
    }
    with out_path.open("wb") as f:
        f.write((json.dumps(head) + "\n").encode("utf-8"))
        co_ue.astype(np.float32).tofile(f)
        tris.astype(np.int32).tofile(f)
        nn_ue[loops].astype(np.float32).tofile(f)
        uv0.astype(np.float32).tofile(f)
        uv1.astype(np.float32).tofile(f)
        mat_ids.astype(np.int32).tofile(f)
    print(f"EXPORTED: {out_path.name:40s} tris={len(tris):5d} bbox={head['bbox_min_cm']}..{head['bbox_max_cm']}", flush=True)
    return head


def render_baked_qa_and_icon(hero_ob):
    """Render 100% pure-4K-baked Cycles QA shots + 1024x1024 studio Gunsmith icon cutout (Port +X profile facing LEFT!)."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 80
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = +0.02

    for o in list(bpy.data.objects):
        o.hide_render = True

    qa_ob = hero_ob.copy()
    qa_ob.data = hero_ob.data.copy()
    qa_ob.name = "QA_HeroGrip"
    qa_ob.hide_render = False
    bpy.context.collection.objects.link(qa_ob)

    world = bpy.data.worlds.new("BakedQAWorld")
    scene.world = world
    world.use_nodes = True
    wbg = world.node_tree.nodes.get("Background")
    if wbg:
        wbg.inputs["Color"].default_value = (0.14, 0.16, 0.19, 1.0)
        wbg.inputs["Strength"].default_value = 0.52

    lights = []
    def add_area(name, loc_mm, tgt_mm, energy, sx_m, sy_m, col_rgb=(1.0, 1.0, 1.0)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy; ld.shape = "RECTANGLE"; ld.size = sx_m; ld.size_y = sy_m; ld.color = col_rgb
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector((loc_mm[0] * 0.001, -loc_mm[1] * 0.001, loc_mm[2] * 0.001))
        tgt = Vector((tgt_mm[0] * 0.001, -tgt_mm[1] * 0.001, tgt_mm[2] * 0.001))
        lo.rotation_euler = (tgt - lo.location).to_track_quat("-Z", "Y").to_euler()
        lights.append(lo)
        return lo

    tgt0 = (0.0, -9.0, -21.0)
    add_area("KeyPort",  ( 360,  240,  260), tgt0, 11.0, 0.34, 0.34, (1.00, 0.99, 0.97))
    add_area("KeyStbd",  (-340, -220,  220), tgt0,  7.5, 0.34, 0.34, (0.95, 0.98, 1.00))
    add_area("RimTop",   (  30, -280,  340), tgt0, 14.0, 0.16, 0.48, (1.00, 1.00, 1.00))
    add_area("RimFront", ( 180,  340,   40), tgt0,  8.0, 0.18, 0.38, (0.97, 0.99, 1.00))
    add_area("FillLow",  ( 160, -120, -220), tgt0,  4.8, 0.32, 0.32, (0.94, 0.96, 1.00))

    def snap(out_path, loc_mm, tgt_mm, res=(1100, 900), lens=72.0, ortho_scale=None, transparent=False):
        cd = bpy.data.cameras.new("_qcam")
        if ortho_scale is not None:
            cd.type = "ORTHO"; cd.ortho_scale = ortho_scale
        else:
            cd.type = "PERSP"; cd.lens = lens
        cd.clip_start = 0.005; cd.clip_end = 10.0
        cam = bpy.data.objects.new("_qcam", cd)
        bpy.context.collection.objects.link(cam)
        cam.location = Vector((loc_mm[0] * 0.001, -loc_mm[1] * 0.001, loc_mm[2] * 0.001))
        tgt = Vector((tgt_mm[0] * 0.001, -tgt_mm[1] * 0.001, tgt_mm[2] * 0.001))
        cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.camera = cam
        scene.render.resolution_x, scene.render.resolution_y = res
        scene.render.film_transparent = transparent
        scene.render.filepath = str(out_path)
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(cam, do_unlink=True)
        bpy.data.cameras.remove(cd)
        print("  BAKED_RENDER:", out_path.name, flush=True)

    # 1) Pure-4K-baked Hero & Macro QA renders
    snap(QA_DIR / "01_baked_hero_port34.png",   ( 248,  198,    8), tgt0, res=(1200, 1000), lens=66.0, transparent=False)
    snap(QA_DIR / "02_baked_macro_bridge.png",  ( 102,   44,   24), (0,   2,  10), res=(1024, 768), lens=80.0, transparent=False)
    snap(QA_DIR / "03_baked_macro_heel.png",    (  66,  -72, -164), (0, -20, -76), res=(1024, 768), lens=72.0, transparent=False)

    # 2) Crisp 1024x1024 Transparent Gunsmith Icon Cutout (Port +X profile, front beak facing LEFT matching live icon!)
    scene.cycles.samples = 96
    try:
        scene.view_settings.look = "AgX - High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = +0.16
    # Slight 7-deg 3/4 rim tilt so the 45° CNC window chamfers, G10 ribs & crimson inlay pin POP cleanly!
    snap(ICON_DIR / "reargrip_phantom_reargrip_raw.png",
         (360, 42, -14), (0.0, -9.0, -21.0), res=(1024, 1024), ortho_scale=0.148, transparent=True)

    for o in [qa_ob] + lights:
        bpy.data.objects.remove(o, do_unlink=True)
    for o in bpy.data.objects:
        o.hide_render = False


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    p_m, f, n_b, uv_bl = load_baked_hero_arrays()
    mats = build_cycles_baked_materials()
    slot_names = ["M_PhantomSL_PBR", "M_PhantomSL_Hardware"]

    # Master 12-Firearm Fitting Table (100% synced with live C++ runtime paths & proven datums!)
    SPECS = [
        {
            "weapon": "m4a1",
            "mesh_name": "SM_M4_PhantomRearGrip",
            "ue_target": "/Game/Weapons/RearGripFinish20260913/M4/phantom/SM_PhantomRearGrip",
            "cut_mode": "full",
            "flattop_collar": False,
            "tf": None,
            "collars": [],
        },
        {
            "weapon": "hk416",
            "mesh_name": "SM_HK416_phantom_reargrip",
            "ue_target": "/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_phantom_reargrip",
            "cut_mode": "beavertail_trim",
            "hero_z_cap": 3.58,
            "flattop_collar": False,
            "tf": dict(target_front_y=-16.65, target_shelf_z=-7.30, target_x_ctr=5.60,
                       yaw_z_deg=180.0, roll_y_deg=-4.6, pitch_x_deg=0.0, sx=1.00, sy=1.00, sz=1.00),
            "collars": [],
        },
        {
            "weapon": "m16a2",
            "mesh_name": "SM_M16_phantom_reargrip",
            "ue_target": "/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes/SM_M16_phantom_reargrip",
            "cut_mode": "flat_shelf",
            "flattop_collar": True,
            "tf": dict(target_front_y=2.95, target_shelf_z=1.84, target_x_ctr=0.00,
                       yaw_z_deg=0.0, roll_y_deg=0.0, pitch_x_deg=0.0, sx=0.98, sy=1.00, sz=1.00),
            "collars": [],
        },
        {
            "weapon": "m24_skeleton",
            "mesh_name": "SM_M24_PistolGrip_phantom",
            "ue_target": "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_PistolGrip_phantom",
            "cut_mode": "flat_shelf",
            "flattop_collar": True,
            "tf": dict(target_front_y=-5.60, target_shelf_z=8.55, target_x_ctr=-0.02,
                       yaw_z_deg=180.0, roll_y_deg=0.0, pitch_x_deg=0.0, sx=0.96, sy=1.00, sz=0.94),
            "collars": [],
        },
        {
            "weapon": "akm",
            "mesh_name": "SM_AKM_PhantomRearGrip",
            "ue_target": "/Game/Weapons/RearGripFinish20260913/AKM/phantom/SM_PhantomRearGrip",
            "cut_mode": "flat_shelf",
            "flattop_collar": True,
            "tf": dict(target_front_y=-0.32, target_shelf_z=1.32, target_x_ctr=0.08,
                       yaw_z_deg=0.0, roll_y_deg=0.0, pitch_x_deg=0.0, sx=0.96, sy=1.00, sz=1.00),
            # Exact 2026-12-23 right-hand ergonomic re-rake (receiver deck Z >= -0.35 cm 100% locked!)
            "akm_rerake": dict(z_lock=-0.35, dy_per_cm=0.20, dy_const=0.42, y_scale=0.92, y_pivot=-5.0, x_scale=0.96),
            # Low-profile AKM receiver slot ferrule closing underside cutout cleanly on Factory / AEGIS-74MC / FireLance!
            "collars": [
                [(0.96, -1.36, 1.52, -4.60, -0.34),
                 (1.22, -1.42, 1.58, -6.55, -0.32),
                 (1.46, -1.42, 1.58, -6.55, -0.32)],
            ],
        },
        {
            "weapon": "a762",
            "mesh_name": "SM_A762_phantom_reargrip",
            "ue_target": "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_phantom_reargrip",
            "cut_mode": "flat_shelf",
            "flattop_collar": False,
            "tf": dict(target_front_y=-0.96, target_shelf_z=1.34, target_x_ctr=0.06,
                       yaw_z_deg=0.0, roll_y_deg=0.0, pitch_x_deg=0.0, sx=0.96, sy=1.00, sz=1.00,
                       top_taper_x=(0.20, 1.92, 0.69)),
            "collars": [
                [(1.05, -0.96, 1.08, -5.00, -0.98),
                 (1.36, -0.94, 1.06, -5.25, -0.98),
                 (1.85, -0.92, 1.04, -5.35, -1.00),
                 (2.38, -0.90, 1.02, -5.35, -1.02)],
            ],
        },
        {
            "weapon": "saiga12k",
            "mesh_name": "SM_Saiga12K_phantom_reargrip",
            "ue_target": "/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_phantom_reargrip",
            "cut_mode": "flat_shelf",
            "flattop_collar": True,
            "tf": dict(target_front_y=-0.98, target_shelf_z=0.85, target_x_ctr=0.08,
                       yaw_z_deg=0.0, roll_y_deg=0.0, pitch_x_deg=0.0, sx=0.95, sy=1.00, sz=1.00),
            "collars": [],
        },
        {
            "weapon": "qbz191",
            "mesh_name": "SM_QBZ191_PhantomRearGrip",
            "ue_target": "/Game/Weapons/RearGripFinish20260913/QBZ191/phantom/SM_PhantomRearGrip",
            "cut_mode": "beavertail_trim",
            "hero_z_cap": 2.86,
            "flattop_collar": False,
            "tf": dict(target_front_y=1.68, target_shelf_z=2.68, target_x_ctr=0.07,
                       yaw_z_deg=0.0, roll_y_deg=0.0, pitch_x_deg=0.0, sx=0.775, sy=1.00, sz=1.00),
            "collars": [],
        },
        {
            "weapon": "pkm",
            "mesh_name": "SM_PKM_phantom_reargrip",
            "ue_target": "/Game/Weapons/PKMLowpoly20260922/Accessories14/Meshes/SM_PKM_phantom_reargrip",
            "cut_mode": "flat_shelf",
            "flattop_collar": False,
            "tf": dict(target_front_y=0.90, target_shelf_z=0.92, target_x_ctr=0.00,
                       yaw_z_deg=0.0, roll_y_deg=0.0, pitch_x_deg=0.0, sx=0.91, sy=0.96, sz=0.93),
            # Bottom ring matches exact PHANTOM-SL trimmed top footprint (X[-1.20,1.20], Y[-3.56,0.88]) -> ZERO rear notch!
            "collars": [
                [(0.76, -1.20, 1.20, -3.56, 0.88),
                 (1.12, -1.24, 1.24, -3.48, 0.90),
                 (1.75, -1.30, 1.30, -3.38, 0.94),
                 (2.49, -1.34, 1.34, -3.28, 0.96)],
            ],
        },
        {
            "weapon": "lmg201",
            "mesh_name": "SM_LMG201_phantom_reargrip",
            "ue_target": "/Game/Weapons/LMG201/Accessories22/Meshes/SM_LMG201_phantom_reargrip",
            "cut_mode": "flat_shelf",
            "flattop_collar": False,
            "tf": dict(target_front_y=1.35, target_shelf_z=-2.28, target_x_ctr=0.08,
                       yaw_z_deg=0.0, roll_y_deg=0.0, pitch_x_deg=0.0, sx=0.96, sy=0.98, sz=0.85),
            # Bottom ring matches exact PHANTOM-SL trimmed top footprint (X[-1.24,1.40], Y[-3.22,1.34]) -> ZERO rear notch!
            "collars": [
                [(-2.42, -1.24, 1.40, -3.22, 1.34),
                 (-1.92, -1.28, 1.44, -3.38, 1.33),
                 (-1.18, -1.32, 1.48, -3.62, 1.30),
                 (-0.48, -1.36, 1.50, -3.84, 1.26),
                 ( 0.45, -1.38, 1.51, -3.96, 1.24)],
            ],
        },
        {
            "weapon": "m249",
            "mesh_name": "SM_M249_phantom_reargrip",
            "ue_target": "/Game/Weapons/M249/CommonParts20261108/Meshes/SM_M249_phantom_reargrip",
            "cut_mode": "flat_shelf",
            "flattop_collar": False,
            # Flush receiver contact (Z=1.68, NO protruding top collar!), front undercut filled +0.95 cm to cleanly enclose stippled stub,
            # wide upper cheek (1.42x) & subtle rear sweep cleanly enveloping M249's permanent integral receiver grip stub!
            "tf": dict(target_front_y=3.34, target_shelf_z=1.68, target_x_ctr=-0.22,
                       yaw_z_deg=0.0, roll_y_deg=-4.9, pitch_x_deg=0.0, sx=0.94, sy=1.00, sz=0.96,
                       top_taper_x=(-3.80, 1.92, 1.44),
                       top_rear_y_shift=(-2.40, 1.92, -0.78),
                       top_front_y_shift=(-4.20, 1.92, +1.05)),
            "collars": [],
        },
        {
            "weapon": "super90",
            "mesh_name": "SM_Super90_phantom_reargrip",
            "ue_target": "/Game/Weapons/Super90/RearGrips20261012/Meshes/SM_Super90_phantom_reargrip",
            "preserve_super90_native_interface": True,
            "cut_mode": "flat_shelf",
            "flattop_collar": False,
            # Mate cleanly with trimmed S90_NativeInterface (Z=-82.06) + deep -83.05..-81.92 wedge closing the 11.5 deg pitch tilt 100%!
            "tf": dict(target_front_y=17.28, target_shelf_z=-81.96, target_x_ctr=0.00,
                       yaw_z_deg=180.0, roll_y_deg=0.0, pitch_x_deg=11.5, sx=0.94, sy=0.88, sz=0.67,
                       top_taper_x=(0.00, 1.92, 0.92)),
            "collars": [
                [(-83.02, -1.16, 1.16, 17.55, 20.88),
                 (-82.55, -1.24, 1.24, 17.48, 20.96),
                 (-82.08, -1.27, 1.27, 17.55, 21.02),
                 (-81.84, -1.26, 1.26, 17.65, 21.05)],
            ],
        },
    ]

    manifest_items = []
    hero_ob = None

    for sp in SPECS:
        w = sp["weapon"]
        ob = build_hero_mesh_object(sp["mesh_name"], p_m, f, n_b, uv_bl, mats)
        if w == "m4a1":
            hero_ob = ob

        # 1) Exact planar bisect cut in Hero UE-cm space BEFORE global weapon placement
        cmode = sp["cut_mode"]
        if cmode == "flat_shelf":
            slice_and_cap_bmesh(ob, (0.0, 0.0, HERO_SHELF_Z), (0.0, 0.0, 1.0), cap_mat_idx=1)
        elif cmode == "beavertail_trim":
            zcap = float(sp.get("hero_z_cap", 4.22))
            if zcap < 4.18:
                slice_and_cap_bmesh(ob, (0.0, 0.0, zcap), (0.0, 0.0, 1.0), cap_mat_idx=1)

        # 2) Optional Concept R2 45° chamfered Flat-Top Mounting Flange Collar (Hero space -> inherits weapon scale/yaw!)
        if sp.get("flattop_collar", False):
            append_flattop_flange_collar_hero(ob, mat_idx=1)

        # 3) Exact per-weapon placement + scale + cant + Jacobian (J^-1)^T custom normal transform
        if sp["tf"] is not None:
            apply_ue_transform_and_deform(ob, make_rigid_transform(**sp["tf"]))

        # 4) Optional AKM 2026-12-23 right-hand ergonomic lower-grip re-rake (Z >= -0.35 cm 100% locked!)
        if "akm_rerake" in sp:
            apply_ue_transform_and_deform(ob, make_akm_20261223_rake_fn(**sp["akm_rerake"]))

        # 5) Optional per-weapon dark-matte CNC adapter / riser / ferrule collar
        for collar_slices in sp["collars"]:
            append_beveled_collar_ue(ob, collar_slices, mat_idx=1, bevel_r=0.18, corner_segs=5)

        # 6) Export UE-cm .bin (GeometryScript direct import -> ZERO FBX scale bugs!)
        out_bin = MESH_DIR / f"{sp['mesh_name']}.bin"
        meta = export_ue_attachment_bin(ob, out_bin, slot_names)
        meta["weapon"] = w
        meta["ue_target"] = sp["ue_target"]
        meta["preserve_super90_native_interface"] = bool(sp.get("preserve_super90_native_interface", False))
        manifest_items.append(meta)

    # Save master fitted .blend (all 12 firearms!) on F: drive
    blend_out = PROD_ROOT / "PhantomSL_All12_Fitted_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    print("SAVED_ALL12_BLEND:", blend_out, flush=True)

    # Render pure-4K-baked QA proofs + 1024x1024 transparent Gunsmith icon raw render (skip if --skip-renders)
    if "--skip-renders" not in sys.argv:
        render_baked_qa_and_icon(hero_ob)

    manifest = {
        "count": len(manifest_items),
        "seconds": round(time.time() - t0, 1),
        "items": manifest_items,
    }
    mpath = MESH_DIR / "manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"PHANTOM_SL_ALL12_FIT_DONE count={len(manifest_items)} total={time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
