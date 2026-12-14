"""
Step 1: Author ALL 12 firearm-fitted Silver Vanguard Rear Grips (replacing `stable_antislip_reargrip`)
        + studio-lit neutral grayscale Gunsmith icon render in Blender 5.1.

Follows WORKFLOW.md §4.1 (D/F dual-drive) & weapon fitting skills:
  - Script on D:  D:/FPS3D/FPSGAME/Tools/Weapons/StableRearGripReplace_20261214/step1_fit_all12_blender.py
  - Master .blend, .bin exports, manifest, IconsRaw on F: F:/FPSGAMEData/ArtProduction/StableRearGripReplace_20261214/
  - Zero destructive decimation; preserves 100% custom split normals across bmesh.ops.bisect_plane
    and transforms normals analytically via (J^-1)^T inverse-transpose Jacobian.
  - Every weapon gets its own verified orientation, roll cant, width, trigger-guard clearance,
    receiver-floor embed, and CNC dark-steel interface collar (M_M4Energy_Hardware) where required.
"""

import json
import math
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

HERO_BIN = Path(r"F:\FPSGAMEData\ArtProduction\M4EnergyAccelerator_20261213\Attachments\SM_M4_EnergyAccel_RearGrip.bin")
TEX_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\M4EnergyAccelerator_20261213\Textures")

PROD     = Path(r"F:\FPSGAMEData\ArtProduction\StableRearGripReplace_20261214")
SRC_DIR  = PROD / "Source"
MESH_DIR = PROD / "Meshes"
ICON_DIR = PROD / "IconsRaw"
for d in (PROD, SRC_DIR, MESH_DIR, ICON_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Clean dark-polymer UV coordinate on T_M4Energy for any internal cap faces (Hardware slot uses flat procedural shader!)
CAP_UV = (0.293, 0.972)

# Hero anatomical constants (UE cm, +X=Left, +Y=Forward, +Z=Up):
#   Top-front corner right behind trigger guard: X=0.0, Y=+3.063, Z=+1.920
#   Flat mounting shelf: Z=+1.920, Y in [-1.27, +3.063], X in [-1.54, +1.54] (width 3.08..3.15 cm)
#   Bottom heel: Z=-8.513 (height from heel to flat shelf = 10.433 cm)
HERO_FRONT_Y = 3.063
HERO_SHELF_Z = 1.920


def load_hero_bin():
    with HERO_BIN.open("rb") as f:
        head = json.loads(f.readline().decode("utf-8"))
        nv = head["vertices"]
        nt = head["triangles"]
        co  = np.fromfile(f, dtype=np.float32, count=nv * 3).reshape(nv, 3).astype(np.float64)
        tri = np.fromfile(f, dtype=np.int32, count=nt * 3).reshape(nt, 3)
        nrm = np.fromfile(f, dtype=np.float32, count=nt * 9).reshape(nt, 3, 3).astype(np.float64)
        uv0 = np.fromfile(f, dtype=np.float32, count=nt * 6).reshape(nt, 3, 2).astype(np.float64)
        uv1 = np.fromfile(f, dtype=np.float32, count=nt * 6).reshape(nt, 3, 2).astype(np.float64)
        mid = np.fromfile(f, dtype=np.int32, count=nt)
    return head, co, tri, nrm, uv0, uv1, mid


def build_blender_mesh_from_hero(name: str, co_ue, tri, nrm_ue, uv0_ue, uv1_ue, mid, mats):
    """Reconstruct exact Blender mesh in right-handed metres (x_b = 0.01*x_ue, y_b = -0.01*y_ue, z_b = 0.01*z_ue).
    Note: Reflecting Y without swapping triangle vertex order converts UE CW front-faces directly back to
    Blender CCW outward front-faces!"""
    co_b = np.column_stack([co_ue[:, 0] * 0.01, -co_ue[:, 1] * 0.01, co_ue[:, 2] * 0.01])
    nrm_b = np.stack([nrm_ue[:, :, 0], -nrm_ue[:, :, 1], nrm_ue[:, :, 2]], axis=2)

    me = bpy.data.meshes.new(name)
    me.from_pydata(co_b.tolist(), [], tri.tolist())
    for m in mats:
        me.materials.append(m)

    uv0_layer = me.uv_layers.new(name="UVMap")
    uv1_layer = me.uv_layers.new(name="UVMap_Aux")

    # Assign per-face material IDs, UVs, and loop custom normals
    loop_normals = []
    for fi, poly in enumerate(me.polygons):
        poly.material_index = int(mid[fi])
        poly.use_smooth = True
        for ci, li in enumerate(poly.loop_indices):
            uv0_layer.data[li].uv = (float(uv0_ue[fi, ci, 0]), float(1.0 - uv0_ue[fi, ci, 1]))
            uv1_layer.data[li].uv = (float(uv1_ue[fi, ci, 0]), float(1.0 - uv1_ue[fi, ci, 1]))
            nv = Vector((float(nrm_b[fi, ci, 0]), float(nrm_b[fi, ci, 1]), float(nrm_b[fi, ci, 2])))
            if nv.length > 1e-6:
                nv.normalize()
            else:
                nv = Vector((0.0, 0.0, 1.0))
            loop_normals.append(nv)

    me.update()
    me.normals_split_custom_set(loop_normals)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def slice_and_cap_bmesh(ob, plane_co_ue, plane_no_ue, cap_mat_idx: int = 1):
    """Exact planar bisect in UE cm space (converted to Blender m) while preserving custom split normals!
    `plane_no_ue` points toward the side to DISCARD (clear_outer=True)."""
    me = ob.data
    me.calc_loop_triangles()
    orig_normals = [Vector(n.vector).normalized() for n in me.corner_normals]

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Store custom loop normals in 3 float loop layers so bisect_plane interpolates them automatically!
    lnx = bm.loops.layers.float.new("cnx")
    lny = bm.loops.layers.float.new("cny")
    lnz = bm.loops.layers.float.new("cnz")
    uv0_l = bm.loops.layers.uv.active
    uv1_l = bm.loops.layers.uv[1] if len(bm.loops.layers.uv) > 1 else None

    li = 0
    for f in bm.faces:
        for lp in f.loops:
            n = orig_normals[li]
            lp[lnx] = n.x
            lp[lny] = n.y
            lp[lnz] = n.z
            li += 1

    # Convert UE cm plane to Blender metres (y_b = -y_ue * 0.01)
    p_co = Vector((plane_co_ue[0] * 0.01, -plane_co_ue[1] * 0.01, plane_co_ue[2] * 0.01))
    p_no = Vector((plane_no_ue[0], -plane_no_ue[1], plane_no_ue[2])).normalized()

    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    res = bmesh.ops.bisect_plane(
        bm,
        geom=geom,
        dist=1e-6,
        plane_co=p_co,
        plane_no=p_no,
        use_snap_center=False,
        clear_outer=True,
        clear_inner=False,
    )

    # Cap cut boundary cleanly with watertight triangulated fill assigned to Hardware slot
    cut_edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    if cut_edges:
        fill_res = bmesh.ops.triangle_fill(bm, edges=cut_edges, use_beauty=True, use_dissolve=False)
        for g in fill_res.get("geom", []):
            if isinstance(g, bmesh.types.BMFace):
                g.material_index = cap_mat_idx
                g.smooth = False
                # Orient cap outward along plane_no
                if g.normal.dot(p_no) < 0.0:
                    g.normal_flip()
                fn = p_no.normalized()
                for lp in g.loops:
                    lp[lnx] = fn.x
                    lp[lny] = fn.y
                    lp[lnz] = fn.z
                    if uv0_l is not None:
                        lp[uv0_l].uv = CAP_UV
                    if uv1_l is not None:
                        lp[uv1_l].uv = CAP_UV

    # Triangulate any n-gons produced by bisect while keeping loop layers intact
    ngons = [f for f in bm.faces if len(f.verts) > 3]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons, quad_method='BEAUTY', ngon_method='BEAUTY')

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

    # Remove temp layers before writing back to mesh
    bm.loops.layers.float.remove(lnx)
    bm.loops.layers.float.remove(lny)
    bm.loops.layers.float.remove(lnz)
    bm.to_mesh(me)
    bm.free()

    me.update()
    me.normals_split_custom_set(out_normals)


def apply_ue_transform_and_deform(ob, transform_fn):
    """Apply an exact smooth 3D mapping `p_ue_out = transform_fn(p_ue_in)` in UE cm space,
    computing the analytic numeric Jacobian J at every vertex so custom split normals transform
    accurately by (J^-1)^T with ZERO shading distortion!"""
    me = ob.data
    me.calc_loop_triangles()

    co_b = np.array([tuple(v.co) for v in me.vertices], dtype=np.float64)
    co_ue = np.column_stack([co_b[:, 0] * 100.0, -co_b[:, 1] * 100.0, co_b[:, 2] * 100.0])

    # Numeric Jacobian per vertex in UE cm (eps = 0.02 cm = 0.2 mm)
    eps = 0.02
    p0 = transform_fn(co_ue)
    px = (transform_fn(co_ue + np.array([eps, 0.0, 0.0])) - p0) / eps
    py = (transform_fn(co_ue + np.array([0.0, eps, 0.0])) - p0) / eps
    pz = (transform_fn(co_ue + np.array([0.0, 0.0, eps])) - p0) / eps
    # J[i] has columns px[i], py[i], pz[i] -> shape (N, 3, 3)
    J = np.stack([px, py, pz], axis=2)
    # Normal matrix = (J^-1)^T
    invJ = np.linalg.inv(J)
    Nmat = np.transpose(invJ, (0, 2, 1))
    # Check determinant sign (must stay positive to preserve outward winding!)
    dets = np.linalg.det(J)
    if np.any(dets <= 0.0):
        raise RuntimeError(f"Negative Jacobian determinant on {ob.name}: min det={dets.min()}")

    # Read existing corner normals in UE space
    orig_nb = np.array([tuple(n.vector) for n in me.corner_normals], dtype=np.float64)
    orig_nue = np.column_stack([orig_nb[:, 0], -orig_nb[:, 1], orig_nb[:, 2]])

    # Map every loop's custom normal by its vertex's Nmat
    new_nb = []
    for poly in me.polygons:
        for li, vi in zip(poly.loop_indices, poly.vertices):
            nu = Nmat[vi] @ orig_nue[li]
            ln = np.linalg.norm(nu)
            if ln > 1e-8:
                nu /= ln
            else:
                nu = np.array([0.0, 0.0, 1.0])
            new_nb.append(Vector((float(nu[0]), float(-nu[1]), float(nu[2]))))

    # Write transformed Blender vertices back
    p_b = np.column_stack([p0[:, 0] * 0.01, -p0[:, 1] * 0.01, p0[:, 2] * 0.01])
    for vi, v in enumerate(me.vertices):
        v.co = (float(p_b[vi, 0]), float(p_b[vi, 1]), float(p_b[vi, 2]))

    me.update()
    me.normals_split_custom_set(new_nb)


def append_beveled_collar_ue(ob, z_slices_ue: list, mat_idx: int = 1, bevel_r: float = 0.16, corner_segs: int = 3):
    """Append a super-clean, watertight, smooth-filleted dark-steel CNC mounting collar / adapter block
    defined by rectangular cross-sections [(z, x0, x1, y0, y1), ...] in UE cm!
    Uses rounded-corner arc segments (corner_segs) for crisp AAA machined look."""
    me = ob.data
    me.calc_loop_triangles()
    orig_normals = [Vector(n.vector).normalized() for n in me.corner_normals]

    bm_c = bmesh.new()
    rings = []
    for (z, x0, x1, y0, y1) in z_slices_ue:
        r = min(bevel_r, 0.35 * (x1 - x0), 0.35 * (y1 - y0))
        # 4 rounded corners in CCW UE XY order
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
        # Reverse order for Blender right-handed CCW after y -> -y
        ring = [bm_c.verts.new((px * 0.01, -py * 0.01, pz * 0.01)) for (px, py, pz) in reversed(pts_ue)]
        rings.append(ring)

    # Side walls between consecutive rings
    for r0, r1 in zip(rings[:-1], rings[1:]):
        n = len(r0)
        for i in range(n):
            j = (i + 1) % n
            f = bm_c.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = mat_idx

    # Bottom & top caps
    fb = bm_c.faces.new(tuple(reversed(rings[0])))
    fb.material_index = mat_idx
    ft = bm_c.faces.new(tuple(rings[-1]))
    ft.material_index = mat_idx

    bmesh.ops.recalc_face_normals(bm_c, faces=list(bm_c.faces))
    bmesh.ops.triangulate(bm_c, faces=list(bm_c.faces), quad_method='BEAUTY', ngon_method='BEAUTY')

    # Extract crisp flat face normals for machined CNC chamfer look
    bm_c.faces.ensure_lookup_table()
    collar_normals = []
    for f in bm_c.faces:
        fn = f.normal.normalized()
        for _ in f.loops:
            collar_normals.append(fn.copy())

    # Append collar geometry onto main mesh preserving exact original loop normals
    bm_main = bmesh.new()
    bm_main.from_mesh(me)
    uv0_l = bm_main.loops.layers.uv[0]
    uv1_l = bm_main.loops.layers.uv[1] if len(bm_main.loops.layers.uv) > 1 else None

    v_map = {}
    for v in bm_c.verts:
        v_map[v.index] = bm_main.verts.new(v.co)
    bm_c.verts.ensure_lookup_table()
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
    all_normals = orig_normals + collar_normals
    if len(all_normals) != len(me.loops):
        raise RuntimeError(f"Normal count mismatch on {ob.name}: {len(all_normals)} vs {len(me.loops)}")
    me.normals_split_custom_set(all_normals)


def make_rigid_transform(
    target_front_y: float,
    target_shelf_z: float,
    target_x_ctr: float,
    yaw_z_deg: float = 0.0,
    roll_y_deg: float = 0.0,
    pitch_x_deg: float = 0.0,
    sx: float = 1.0,
    sy: float = 1.0,
    sz: float = 1.0,
    top_taper_x: tuple = None,  # (z_hero_start, z_hero_end, end_sx_ratio)
):
    """Build exact smooth UE-cm mapping anchored at Hero top-front corner (0, HERO_FRONT_Y, HERO_SHELF_Z).
    Order:
      1. Shift to anchor-local coords q = p - (0, HERO_FRONT_Y, HERO_SHELF_Z)
      2. Scale (sx, sy, sz) + optional smooth upper-collar X taper
      3. Pitch around X (in UE cm: rotates Y/Z; positive pitch_x moves bottom -Z toward +Y, making grip MORE vertical!)
      4. Yaw around Z (180 deg flips +Y Forward -> -Y Forward AND +X -> -X, det=+1!)
      5. Roll around Y (in UE cm: X' = X*cos(r) + Z*sin(r), Z' = -X*sin(r) + Z*cos(r); negative roll_y leans +Z toward -X!)
      6. Translate to (target_x_ctr, target_front_y, target_shelf_z)
    """
    ay = HERO_FRONT_Y
    az = HERO_SHELF_Z
    cp, sp = math.cos(math.radians(pitch_x_deg)), math.sin(math.radians(pitch_x_deg))
    cy, sy_r = math.cos(math.radians(yaw_z_deg)), math.sin(math.radians(yaw_z_deg))
    cr, sr = math.cos(math.radians(roll_y_deg)), math.sin(math.radians(roll_y_deg))

    def fn(pts: np.ndarray) -> np.ndarray:
        qx = pts[:, 0].copy()
        qy = pts[:, 1] - ay
        qz = pts[:, 2] - az

        # Optional smooth top X taper (e.g., A762 inside EMRail channel or Super90 into S90_NativeInterface)
        if top_taper_x is not None:
            z0, z1, end_ratio = top_taper_x
            t = np.clip((pts[:, 2] - z0) / max(1e-5, z1 - z0), 0.0, 1.0)
            t = t * t * (3.0 - 2.0 * t)
            qx = qx * (1.0 + (end_ratio - 1.0) * t)

        qx = qx * sx
        qy = qy * sy
        qz = qz * sz

        # Pitch around X: positive pitch tilts bottom (-Z) forward (+Y), reducing rake angle!
        if abs(pitch_x_deg) > 1e-6:
            ny = qy * cp - qz * sp
            nz = qy * sp + qz * cp
            qy, qz = ny, nz

        # Yaw around Z (det=+1)
        if abs(yaw_z_deg) > 1e-6:
            nx = qx * cy - qy * sy_r
            ny = qx * sy_r + qy * cy
            qx, qy = nx, ny

        # Roll around Y (det=+1): negative roll tilts +Z toward -X (dX/dZ = sin(r)/cos(r) < 0)
        if abs(roll_y_deg) > 1e-6:
            nx = qx * cr + qz * sr
            nz = -qx * sr + qz * cr
            qx, qz = nx, nz

        return np.column_stack([qx + target_x_ctr, qy + target_front_y, qz + target_shelf_z])

    return fn


def export_ue_attachment_bin(ob, out_path: Path, slot_names: list):
    """Export StaticMesh .bin in exact UE cm coordinates with custom split normals + UV0 + UV1 + per-tri mat_ids."""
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

    # Deduplicate any identical triangles safely
    _, inv, counts = np.unique(np.sort(tris, axis=1), axis=0, return_inverse=True, return_counts=True)
    keep = counts[inv] == 1
    tris = tris[keep]
    loops = loops[keep]
    mat_ids = mat_ids[keep]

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
    print(f"EXPORTED: {out_path.name:42s} tris={len(tris):5d} bbox={head['bbox_min_cm']}..{head['bbox_max_cm']}", flush=True)
    return head


def build_cycles_materials():
    """Materials for Blender master + bright crisp neutral-grayscale Gunsmith icon rendering."""
    m_pbr = bpy.data.materials.new("M_StableRearGrip_PBR")
    m_pbr.use_nodes = True
    nt = m_pbr.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    im_bc  = bpy.data.images.load(str(TEX_DIR / "T_M4Energy_BC.png"), check_existing=True)
    im_orm = bpy.data.images.load(str(TEX_DIR / "T_M4Energy_ORM.png"), check_existing=True)
    im_orm.colorspace_settings.name = "Non-Color"
    im_n   = bpy.data.images.load(str(TEX_DIR / "T_M4Energy_N.png"), check_existing=True)
    im_n.colorspace_settings.name = "Non-Color"

    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = im_bc
    # Rich dark tactical gunmetal base (matches OLD Stable & REF Balanced medallion tone!)
    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = 0.04
    hsv.inputs["Value"].default_value = 0.72
    nt.links.new(t_bc.outputs["Color"], hsv.inputs["Color"])
    nt.links.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])

    t_orm = nt.nodes.new("ShaderNodeTexImage"); t_orm.image = im_orm
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.inputs["From Min"].default_value = 0.0
    rmap.inputs["From Max"].default_value = 1.0
    rmap.inputs["To Min"].default_value = 0.22
    rmap.inputs["To Max"].default_value = 0.50
    nt.links.new(sep.outputs["Green"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])
    # Blend subtle metallic sheen on bevels so diagonal grip ribs catch razor-sharp silver rim highlights
    mmap = nt.nodes.new("ShaderNodeMapRange")
    mmap.inputs["From Min"].default_value = 0.0
    mmap.inputs["From Max"].default_value = 1.0
    mmap.inputs["To Min"].default_value = 0.28
    mmap.inputs["To Max"].default_value = 0.85
    nt.links.new(sep.outputs["Blue"], mmap.inputs["Value"])
    nt.links.new(mmap.outputs["Result"], bsdf.inputs["Metallic"])

    t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = im_n
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.35
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    m_hw = bpy.data.materials.new("M_StableRearGrip_Hardware")
    m_hw.use_nodes = True
    nt2 = m_hw.node_tree
    bsdf2 = nt2.nodes.get("Principled BSDF")
    bsdf2.inputs["Base Color"].default_value = (0.16, 0.17, 0.19, 1.0)
    bsdf2.inputs["Metallic"].default_value = 0.82
    bsdf2.inputs["Roughness"].default_value = 0.28

    return [m_pbr, m_hw]


def render_grayscale_icon(hero_ob):
    """Render bright, high-contrast neutral grayscale 1024x1024 RGBA side-view of Silver Vanguard rear grip
    (matching the exact style & orientation of FramedFirearms/reargrip_stable_antislip_reargrip.png!)."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 96
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 1024
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = -0.15

    # Hide all objects except a clean studio copy of hero_ob
    for o in list(bpy.data.objects):
        o.hide_render = True

    icon_ob = hero_ob.copy()
    icon_ob.data = hero_ob.data.copy()
    icon_ob.name = "IconRender_Grip"
    icon_ob.hide_render = False
    bpy.context.collection.objects.link(icon_ob)

    # Center grip at origin with clean crisp side profile (only 4 deg yaw so front cut face never flashes white!)
    verts = np.array([tuple(v.co) for v in icon_ob.data.vertices])
    ctr = 0.5 * (verts.min(axis=0) + verts.max(axis=0))
    icon_ob.location = (-ctr[0], -ctr[1], -ctr[2])
    icon_ob.rotation_euler = (math.radians(-2.0), math.radians(3.0), math.radians(4.5))

    # Dark dramatic studio environment so gunmetal darks stay deep and silver rims POP cleanly!
    world = bpy.data.worlds.new("IconStudioWorld")
    scene.world = world
    world.use_nodes = True
    wbg = world.node_tree.nodes.get("Background")
    if wbg:
        wbg.inputs["Color"].default_value = (0.08, 0.09, 0.11, 1.0)
        wbg.inputs["Strength"].default_value = 0.35

    # Camera on +X looking toward origin (orthographic -> crisp weapon-part technical silhouette!)
    cam_d = bpy.data.cameras.new("IconCam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 0.158
    cam = bpy.data.objects.new("IconCam", cam_d)
    bpy.context.collection.objects.link(cam)
    cam.location = (0.45, 0.0, 0.0)
    cam.rotation_euler = (math.radians(90.0), 0.0, math.radians(90.0))
    scene.camera = cam

    def add_area(name, loc, target, energy, sx, sy, color=(1.0, 1.0, 1.0)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.shape = "RECTANGLE"
        ld.size = sx
        ld.size_y = sy
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        direction = Vector(target) - Vector(loc)
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lo

    # High-contrast tactical gunmetal studio lighting: strong narrow rim strips + raking key across diagonal ribs!
    add_area("KeyRake", (0.28, -0.26,  0.32), (0, 0, 0), 26.0, 0.24, 0.24, (0.98, 0.99, 1.00))
    add_area("RimBack", (-0.16, 0.28,  0.26), (0, 0, 0), 68.0, 0.14, 0.38, (1.00, 1.00, 1.00))
    add_area("RimFnt",  (-0.10,-0.34, -0.06), (0, 0, 0), 48.0, 0.12, 0.36, (0.96, 0.98, 1.00))
    add_area("FillLow", (0.38,  0.14, -0.24), (0, 0, 0),  6.5, 0.36, 0.24, (0.92, 0.95, 1.00))

    out_raw = ICON_DIR / "reargrip_stable_antislip_reargrip_raw.png"
    scene.render.filepath = str(out_raw)
    bpy.ops.render.render(write_still=True)
    print("RENDERED_ICON_RAW:", out_raw, flush=True)

    # Clean up icon render objects so master .blend only contains clean weapon grips
    for o in list(bpy.data.objects):
        if o.name in ("IconRender_Grip", "IconCam", "KeyRake", "RimBack", "RimFnt", "FillLow"):
            bpy.data.objects.remove(o, do_unlink=True)
        else:
            o.hide_render = False


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    head, co_ue, tri, nrm_ue, uv0_ue, uv1_ue, mid = load_hero_bin()
    mats = build_cycles_materials()
    slot_names = ["M_StableRearGrip_PBR", "M_StableRearGrip_Hardware"]

    # Master weapon specification table (all 12 firearms supporting stable_antislip_reargrip)
    SPECS = [
        {
            "weapon": "m4a1",
            "mesh_name": "SM_M4_StableAntiSlipRearGrip",
            "ue_target": "/Game/Weapons/StableRearGripV2_20261214/M4/SM_M4_StableAntiSlipRearGrip",
            "cut_mode": "full",
            "tf": None,
            "collars": [],
        },
        {
            "weapon": "hk416",
            "mesh_name": "SM_HK416_stable_antislip_reargrip",
            "ue_target": "/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_stable_antislip_reargrip",
            "cut_mode": "beavertail_trim",
            "hero_z_cap": 3.58,   # After placement: shelf=-7.30, top tang=-5.64 (embedded +1.3mm into HK416 tang -5.77!)
            "tf": dict(target_front_y=-16.65, target_shelf_z=-7.30, target_x_ctr=5.60,
                       yaw_z_deg=180.0, roll_y_deg=-4.6, pitch_x_deg=0.0, sx=1.00, sy=1.00, sz=1.00),
            "collars": [],
        },
        {
            "weapon": "m16a2",
            "mesh_name": "SM_M16_stable_antislip_reargrip",
            "ue_target": "/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes/SM_M16_stable_antislip_reargrip",
            "cut_mode": "flat_shelf",
            "tf": dict(target_front_y=2.95, target_shelf_z=1.84, target_x_ctr=0.00,
                       yaw_z_deg=0.0, roll_y_deg=0.0, pitch_x_deg=0.0, sx=0.98, sy=1.00, sz=1.00),
            "collars": [],
        },
        {
            "weapon": "m24_skeleton",
            "mesh_name": "SM_M24_PistolGrip_stable",
            "ue_target": "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_PistolGrip_stable",
            "cut_mode": "flat_shelf",
            "tf": dict(target_front_y=-5.60, target_shelf_z=8.55, target_x_ctr=-0.02,
                       yaw_z_deg=180.0, roll_y_deg=0.0, pitch_x_deg=0.0, sx=0.96, sy=1.00, sz=0.94),
            "collars": [],
        },
        {
            "weapon": "akm",
            "mesh_name": "SM_AKM_StableAntiSlipRearGrip",
            "ue_target": "/Game/Weapons/StableRearGripV2_20261214/AKM/SM_AKM_StableAntiSlipRearGrip",
            "cut_mode": "flat_shelf",
            "tf": dict(target_front_y=-0.32, target_shelf_z=1.32, target_x_ctr=0.08,
                       yaw_z_deg=0.0, roll_y_deg=0.0, pitch_x_deg=0.0, sx=0.96, sy=1.00, sz=1.00),
            # Low-profile AKM receiver slot ferrule closing underside cutout cleanly on factory + blackfalcon
            "collars": [
                [(0.96, -1.36, 1.52, -4.60, -0.34),
                 (1.22, -1.42, 1.58, -6.55, -0.32),
                 (1.46, -1.42, 1.58, -6.55, -0.32)],
            ],
        },
        {
            "weapon": "a762",
            "mesh_name": "SM_A762_stable_antislip_reargrip",
            "ue_target": "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_stable_antislip_reargrip",
            "cut_mode": "flat_shelf",
            # Taper top 1.6 cm smoothly to X width 2.04 cm so it seats cleanly inside EMRail steel receiver slot!
            "tf": dict(target_front_y=-0.96, target_shelf_z=1.34, target_x_ctr=0.06,
                       yaw_z_deg=0.0, roll_y_deg=0.0, pitch_x_deg=0.0, sx=0.96, sy=1.00, sz=1.00,
                       top_taper_x=(0.20, 1.92, 0.69)),
            # Dark-matte AK trunnion collar rising cleanly to Z=+2.38: seals A762 Factory (Z=2.18) AND hides 100% inside EMRail!
            "collars": [
                [(1.05, -0.96, 1.08, -5.00, -0.98),
                 (1.36, -0.94, 1.06, -5.25, -0.98),
                 (1.85, -0.92, 1.04, -5.35, -1.00),
                 (2.38, -0.90, 1.02, -5.35, -1.02)],
            ],
        },
        {
            "weapon": "saiga12k",
            "mesh_name": "SM_Saiga12K_stable_antislip_reargrip",
            "ue_target": "/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_stable_antislip_reargrip",
            "cut_mode": "flat_shelf",
            "tf": dict(target_front_y=-0.98, target_shelf_z=0.85, target_x_ctr=0.08,
                       yaw_z_deg=0.0, roll_y_deg=0.0, pitch_x_deg=0.0, sx=0.95, sy=1.00, sz=1.00),
            "collars": [],
        },
        {
            "weapon": "qbz191",
            "mesh_name": "SM_QBZ191_StableAntiSlipRearGrip",
            "ue_target": "/Game/Weapons/StableRearGripV2_20261214/QBZ191/SM_QBZ191_StableAntiSlipRearGrip",
            "cut_mode": "beavertail_trim",
            "hero_z_cap": 2.86,   # Shelf at +2.68, contoured rear tang rises smoothly to +3.62 (embedded into QBZ rear step!)
            "tf": dict(target_front_y=1.68, target_shelf_z=2.68, target_x_ctr=0.07,
                       yaw_z_deg=0.0, roll_y_deg=0.0, pitch_x_deg=0.0, sx=0.775, sy=1.00, sz=1.00),
            "collars": [],
        },
        {
            "weapon": "pkm",
            "mesh_name": "SM_PKM_stable_antislip_reargrip",
            "ue_target": "/Game/Weapons/PKMLowpoly20260922/Accessories14/Meshes/SM_PKM_stable_antislip_reargrip",
            "cut_mode": "flat_shelf",
            "tf": dict(target_front_y=0.90, target_shelf_z=0.92, target_x_ctr=0.00,
                       yaw_z_deg=0.0, roll_y_deg=0.0, pitch_x_deg=0.0, sx=0.91, sy=0.96, sz=0.93),
            # Smoothly tapered dark-matte PKM upper collar (bottom matches exact grip shelf perimeter -> zero boxy step!)
            "collars": [
                [(0.68, -1.33, 1.33, -2.96, 0.88),
                 (1.05, -1.35, 1.35, -3.05, 0.90),
                 (1.65, -1.38, 1.38, -3.18, 0.94),
                 (2.49, -1.38, 1.38, -3.26, 0.98)],
            ],
        },
        {
            "weapon": "lmg201",
            "mesh_name": "SM_LMG201_stable_antislip_reargrip",
            "ue_target": "/Game/Weapons/LMG201/Accessories22/Meshes/SM_LMG201_stable_antislip_reargrip",
            "cut_mode": "flat_shelf",
            "tf": dict(target_front_y=1.35, target_shelf_z=-2.28, target_x_ctr=0.08,
                       yaw_z_deg=0.0, roll_y_deg=0.0, pitch_x_deg=0.0, sx=0.96, sy=0.98, sz=0.85),
            # Smoothly tapered dark-matte LMG201 upper riser collar (bottom hugs exact grip shelf -> zero boxy overhang!)
            "collars": [
                [(-2.52, -1.32, 1.48, -2.74, 1.33),
                 (-2.05, -1.34, 1.49, -2.92, 1.33),
                 (-1.25, -1.36, 1.50, -3.38, 1.30),
                 (-0.55, -1.38, 1.51, -3.86, 1.26),
                 ( 0.45, -1.38, 1.51, -3.96, 1.24)],
            ],
        },
        {
            "weapon": "m249",
            "mesh_name": "SM_M249_stable_antislip_reargrip",
            "ue_target": "/Game/Weapons/M249/CommonParts20261108/Meshes/SM_M249_stable_antislip_reargrip",
            "cut_mode": "flat_shelf",
            # M249 lower receiver drops to Z=+0.76 at rear and Z=+1.70 at front: flat shelf at Z=+1.82 seats 100% flush with zero rear poke-through!
            "tf": dict(target_front_y=3.32, target_shelf_z=1.82, target_x_ctr=-0.22,
                       yaw_z_deg=0.0, roll_y_deg=-4.9, pitch_x_deg=0.0, sx=0.94, sy=1.00, sz=0.98),
            "collars": [],
        },
        {
            "weapon": "super90",
            "mesh_name": "SM_Super90_stable_antislip_reargrip",
            "ue_target": "/Game/Weapons/Super90/RearGrips20261012/Meshes/SM_Super90_stable_antislip_reargrip",
            "preserve_super90_native_interface": True,  # Step 2 UE script merges exact S90_NativeInterface (Z=-82.30..-78.79) with dark-matte polymer material!
            "cut_mode": "flat_shelf",
            "tf": dict(target_front_y=16.76, target_shelf_z=-81.82, target_x_ctr=0.00,
                       yaw_z_deg=180.0, roll_y_deg=0.0, pitch_x_deg=11.5, sx=0.94, sy=0.82, sz=0.65,
                       top_taper_x=(0.00, 1.92, 0.85)),
            # Seamless dark-matte transition bezel seated flush into S90_NativeInterface bottom mouth (zero notch!)
            "collars": [
                [(-82.58, -1.25, 1.25, 16.74, 20.28),
                 (-82.22, -1.29, 1.29, 16.70, 20.92),
                 (-81.82, -1.28, 1.28, 16.72, 21.02)],
            ],
        },
    ]

    manifest_items = []
    hero_for_icon = None

    for sp in SPECS:
        w = sp["weapon"]
        ob = build_blender_mesh_from_hero(sp["mesh_name"], co_ue, tri, nrm_ue, uv0_ue, uv1_ue, mid, mats)
        if w == "m4a1":
            hero_for_icon = ob

        # 1. Exact planar bisect cut in Hero UE-cm space BEFORE global weapon placement
        cmode = sp["cut_mode"]
        if cmode == "flat_shelf":
            slice_and_cap_bmesh(ob, (0.0, 0.0, HERO_SHELF_Z), (0.0, 0.0, 1.0), cap_mat_idx=1)
        elif cmode == "beavertail_trim":
            zcap = float(sp.get("hero_z_cap", 4.22))
            if zcap < 4.20:
                slice_and_cap_bmesh(ob, (0.0, 0.0, zcap), (0.0, 0.0, 1.0), cap_mat_idx=1)

        # 2. Exact weapon placement + scale + cant + Jacobian custom normal transform
        if sp["tf"] is not None:
            tf_fn = make_rigid_transform(**sp["tf"])
            apply_ue_transform_and_deform(ob, tf_fn)

        # 3. Optional CNC dark-steel adapter collar / receiver ferrule
        for collar_slices in sp["collars"]:
            append_beveled_collar_ue(ob, collar_slices, mat_idx=1, bevel_r=0.14)

        # 4. Export UE cm .bin
        out_bin = MESH_DIR / f"{sp['mesh_name']}.bin"
        meta = export_ue_attachment_bin(ob, out_bin, slot_names)
        meta["weapon"] = w
        meta["ue_target"] = sp["ue_target"]
        meta["preserve_super90_native_interface"] = bool(sp.get("preserve_super90_native_interface", False))
        manifest_items.append(meta)

    # Save master .blend BEFORE rendering icon (clean scene with all 12 objects)
    blend_out = SRC_DIR / "StableRearGrip_All12_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    print("SAVED_BLEND:", blend_out, flush=True)

    # Render bright neutral grayscale Gunsmith icon from the hero M4 Silver Vanguard grip!
    render_grayscale_icon(hero_for_icon)

    manifest = {
        "source_hero": str(HERO_BIN),
        "count": len(manifest_items),
        "items": manifest_items,
    }
    mpath = MESH_DIR / "manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("WROTE_MANIFEST:", mpath, flush=True)
    print("STEP1_ALL12_BLENDER_DONE", flush=True)


if __name__ == "__main__":
    main()
