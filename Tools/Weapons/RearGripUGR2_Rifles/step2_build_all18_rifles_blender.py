r"""Step 2 (Full 18-Rifle Production UGR-2 Rollout):
1. Builds ALL 6 universal zero-protrusion Semicircular Tapered-D `倒 L` grips (ZERO external caps, `18.8->20.8x33.6 mm`,
   hidden internal interlock tenon strictly `Z in [-2.12, -0.04]` so 100% invisible even on M16A2's 23.5 mm guard ear):
     - SM_UGR2_PhantomSL
     - SM_UGR2_StableAntiSlip
     - SM_UGR2_Balanced
     - SM_UGR2_HK416Tactical
     - SM_UGR2_QBZ191_Obsidian
     - SM_UGR2_QBZ191_Argent
2. Upgrades ALL 18 Rifle SkeletalMeshes (6 rifle platforms x 3 bodies) + `SM_AKM_RedRidge_Exterior`:
     - Exact per-rifle UGR-2 `倒 L` mount & guard geometry
     - 17 tailored 2K Cycles GPU PBR guard texture sets (BC + DirectX Normal + ORM)
     - In-place convergence of every rifle's built-in stock ("标准") factory rear grip
     - Hard `shape_keys_after == shape_keys_before` assertion on every SkeletalMesh
     - Exports `SM_AKM_IdleMag_Preview.bin` for offline D3D12 AKM verification
"""
import json, math, sys, time
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ugr2_cnc_guard_builder_v2 import build_refined_ugr2_guard_and_bake
from ugr2_smooth_conformal import (
    make_c2_conformal_grip_deformer,
    taubin_fair_upper_collar_ue,
    recompute_clean_collar_normals,
    smootherstep5,
)

t0 = time.time()

PHANTOM_WORK = Path(r"D:\FPS3D\FPSGAME\Work\PhantomRearGripV2_20261224\Model_R1")
WORK_DIR     = Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_Rifles")
MAN          = json.loads((WORK_DIR / "rifles_export_manifest.json").read_text(encoding="utf-8"))
AUD          = json.loads((WORK_DIR / "rifles_geometry_audit.json").read_text(encoding="utf-8"))
MESH_DIR     = WORK_DIR / "Meshes"
FBX_OUT_DIR  = WORK_DIR / "ModifiedFBX"
MESH_DIR.mkdir(parents=True, exist_ok=True)
FBX_OUT_DIR.mkdir(parents=True, exist_ok=True)

# Exact UGR-2 Semicircular Tapered-D `倒 L` Constants (UE cm, origin = 90° inner corner)
L_HW_REAR  = 1.04   # 20.8 mm mid width
L_HW_FRONT = 0.94   # 18.8 mm front seam width (exact match to 19.0 mm guard ear -> zero bulge)
L_Y_REAR   = -3.36  # 33.6 mm total deck length ending in true 180° semicircle
L_R_REAR   = 1.035
L_Z_GUARD  = -3.43
CAP_UV     = (0.02, 0.02)


def smoothstep_np(e0, e1, x):
    t = np.clip((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def quat_axis_angle(axis, deg):
    rad = math.radians(deg) * 0.5
    s = math.sin(rad); c = math.cos(rad)
    return (axis[0]*s, axis[1]*s, axis[2]*s, c)


def quat_mul(q1, q2):
    x1, y1, z1, w1 = q1; x2, y2, z2, w2 = q2
    return (w1*x2+x1*w2+y1*z2-z1*y2, w1*y2-x1*z2+y1*w2+z1*x2, w1*z2+x1*y2-y1*x2+z1*w2, w1*w2-x1*x2-y1*y2-z1*z2)


def compose_mount(tx, ty, tz, yaw_z=0.0, roll_y=0.0, pitch_x=0.0, sx=1.0, sy=1.0, sz=1.0):
    qp = quat_axis_angle((1.0, 0.0, 0.0), pitch_x)
    qy = quat_axis_angle((0.0, 0.0, 1.0), yaw_z)
    qr = quat_axis_angle((0.0, 1.0, 0.0), roll_y)
    q = quat_mul(qr, quat_mul(qy, qp))
    n = math.sqrt(sum(c*c for c in q))
    q = tuple(c / n for c in q)
    return {"t": [round(float(tx),4), round(float(ty),4), round(float(tz),4)],
            "q": [round(float(c),6) for c in q],
            "s": [round(float(sx),4), round(float(sy),4), round(float(sz),4)]}


def hw_of_y(y, hw_rear=L_HW_REAR, hw_front=L_HW_FRONT, y_rear=L_Y_REAR, y_front=0.0, r_rear=L_R_REAR):
    y_tang = y_rear + min(r_rear, hw_rear * 0.995)
    u = smoothstep_np(y_tang, y_front, y)
    return hw_rear * (1.0 - u) + hw_front * u


def sample_tapered_d_2d(n_pts=48, hw_rear=L_HW_REAR, hw_front=L_HW_FRONT, y_rear=L_Y_REAR, y_front=0.0, r_front=0.10, r_rear=L_R_REAR):
    r_f = min(r_front, hw_front * 0.42, (y_front - y_rear) * 0.25)
    r_r = min(r_rear,  hw_rear  * 0.995, (y_front - y_rear) * 0.48)
    dense = []
    corners = [
        ( +hw_front - r_f, y_front - r_f, r_f, 0.0,           0.5 * math.pi),
        ( -hw_front + r_f, y_front - r_f, r_f, 0.5 * math.pi, math.pi),
        ( -hw_rear  + r_r, y_rear  + r_r, r_r, math.pi,       1.5 * math.pi),
        ( +hw_rear  - r_r, y_rear  + r_r, r_r, 1.5 * math.pi, 2.0 * math.pi),
    ]
    for cx, cy, rr, a0, a1 in corners:
        for s in range(12):
            a = a0 + (a1 - a0) * (s / 11.0)
            dense.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    dense = np.array(dense, dtype=np.float64)
    closed = np.vstack([dense, dense[0:1]])
    cum = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(closed, axis=0), axis=1))])
    tgt = np.linspace(0.0, cum[-1], n_pts, endpoint=False)
    return np.column_stack([np.interp(tgt, cum, closed[:,0]), np.interp(tgt, cum, closed[:,1])])


def clamp_xy_to_tapered_d(pts_xy: np.ndarray, hw_rear=L_HW_REAR, hw_front=L_HW_FRONT, y_rear=L_Y_REAR, y_front=0.0, r_front=0.10, r_rear=L_R_REAR) -> np.ndarray:
    r_f = min(r_front, hw_front * 0.42, (y_front - y_rear) * 0.25)
    r_r = min(r_rear,  hw_rear  * 0.995, (y_front - y_rear) * 0.48)
    out = pts_xy.copy()
    out[:, 1] = np.clip(out[:, 1], y_rear, y_front)
    hw_loc = hw_of_y(out[:, 1], hw_rear=hw_rear, hw_front=hw_front, y_rear=y_rear, y_front=y_front, r_rear=r_r)
    out[:, 0] = np.clip(out[:, 0], -hw_loc, hw_loc)
    ix_f = hw_front - r_f; iy_f = y_front - r_f
    mf = (np.abs(out[:,0]) > ix_f) & (out[:,1] > iy_f)
    if np.any(mf):
        ox = np.abs(out[mf,0]) - ix_f; oy = out[mf,1] - iy_f
        d = np.sqrt(ox*ox + oy*oy); over = d > r_f
        if np.any(over):
            idx = np.where(mf)[0][over]; sc = r_f / np.maximum(d[over], 1e-8)
            out[idx, 0] = np.sign(out[idx, 0]) * (ix_f + ox[over] * sc)
            out[idx, 1] = iy_f + oy[over] * sc
    ix_r = hw_rear - r_r; iy_r = y_rear + r_r
    mr = (np.abs(out[:,0]) >= ix_r) & (out[:,1] < iy_r)
    if np.any(mr):
        ox = np.abs(out[mr,0]) - ix_r; oy = iy_r - out[mr,1]
        d = np.sqrt(ox*ox + oy*oy); over = d > r_r
        if np.any(over):
            idx = np.where(mr)[0][over]; sc = r_r / np.maximum(d[over], 1e-8)
            out[idx, 0] = np.sign(out[idx, 0]) * (ix_r + ox[over] * sc)
            out[idx, 1] = iy_r - oy[over] * sc
    return out


def apply_jacobian_deform_ue(ob, deform_ue_fn):
    me = ob.data; me.calc_loop_triangles()
    co_b = np.array([tuple(v.co) for v in me.vertices], dtype=np.float64)
    co_ue = np.column_stack([co_b[:,0]*100.0, -co_b[:,1]*100.0, co_b[:,2]*100.0])
    eps = 0.015
    p0 = deform_ue_fn(co_ue)
    px = (deform_ue_fn(co_ue + np.array([eps,0,0])) - p0) / eps
    py = (deform_ue_fn(co_ue + np.array([0,eps,0])) - p0) / eps
    pz = (deform_ue_fn(co_ue + np.array([0,0,eps])) - p0) / eps
    J = np.stack([px, py, pz], axis=2)
    good = np.linalg.det(J) > 1e-4
    Nmat = np.broadcast_to(np.eye(3), (len(co_ue), 3, 3)).copy()
    if np.any(good): Nmat[good] = np.transpose(np.linalg.inv(J[good]), (0, 2, 1))
    orig_nb = np.array([tuple(n.vector) for n in me.corner_normals], dtype=np.float64)
    orig_nue = np.column_stack([orig_nb[:,0], -orig_nb[:,1], orig_nb[:,2]])
    new_nb = []
    for poly in me.polygons:
        for li, vi in zip(poly.loop_indices, poly.vertices):
            nu = Nmat[vi] @ orig_nue[li]
            ln = np.linalg.norm(nu)
            nu = (nu / ln) if ln > 1e-8 else np.array([0.0, 0.0, 1.0])
            new_nb.append(Vector((float(nu[0]), float(-nu[1]), float(nu[2]))))
    p_b = np.column_stack([p0[:,0]*0.01, -p0[:,1]*0.01, p0[:,2]*0.01])
    for vi, v in enumerate(me.vertices): v.co = (float(p_b[vi,0]), float(p_b[vi,1]), float(p_b[vi,2]))
    me.update(); me.normals_split_custom_set(new_nb)


def build_lofted_solid_ue(name: str, rings_ue: list, mat_name: str, crease_deg=34.0):
    bm = bmesh.new()
    bm_rings = [[bm.verts.new((px*0.01, -py*0.01, pz*0.01)) for (px, py, pz) in ring] for ring in rings_ue]
    n_seg = len(bm_rings[0])
    for r0, r1 in zip(bm_rings[:-1], bm_rings[1:]):
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k])); f.smooth = True
    fb = bm.faces.new(tuple(reversed(bm_rings[0]))); fb.smooth = False
    ft = bm.faces.new(tuple(bm_rings[-1])); ft.smooth = False
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method="BEAUTY", ngon_method="BEAUTY")
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name))
    me.update(); me.calc_loop_triangles()
    uv0 = me.uv_layers.new(name="UVMap"); uv1 = me.uv_layers.new(name="UVMap_Aux")
    uv_arr = np.zeros((len(me.loops), 2), dtype=np.float32)
    for poly in me.polygons:
        n = poly.normal; ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            uv_arr[li] = (v.y*8+0.5, v.z*8+0.5) if (ax>=ay and ax>=az) else ((v.x*8+0.5, v.z*8+0.5) if (ay>=ax and ay>=az) else (v.x*8+0.5, v.y*8+0.5))
    uv0.data.foreach_set("uv", uv_arr.ravel()); uv1.data.foreach_set("uv", uv_arr.ravel())
    f_normals = [Vector(p.normal).normalized() for p in me.polygons]
    v_polys = [[] for _ in range(len(me.vertices))]
    for pi, p in enumerate(me.polygons):
        for vi in p.vertices: v_polys[vi].append(pi)
    cos_t = math.cos(math.radians(crease_deg))
    cn = []
    for pi, p in enumerate(me.polygons):
        fn = f_normals[pi]
        for vi in p.vertices:
            acc = Vector((0, 0, 0))
            for opi in v_polys[vi]:
                if fn.dot(f_normals[opi]) >= cos_t:
                    acc += f_normals[opi] * me.polygons[opi].area
            cn.append(acc.normalized() if acc.length > 1e-8 else fn.copy())
    me.normals_split_custom_set(cn)
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    return ob


def slice_top_and_shift(ob, z_cut_ue: float, shift_ue: tuple, cap_mat_idx: int = 0):
    me = ob.data; me.calc_loop_triangles()
    orig_n = [Vector(n.vector).normalized() for n in me.corner_normals]
    bm = bmesh.new(); bm.from_mesh(me)
    lnx = bm.loops.layers.float.new("cnx"); lny = bm.loops.layers.float.new("cny"); lnz = bm.loops.layers.float.new("cnz")
    uv0_l = bm.loops.layers.uv[0]; uv1_l = bm.loops.layers.uv[1] if len(bm.loops.layers.uv) > 1 else None
    li = 0
    for f in bm.faces:
        for lp in f.loops:
            nv = orig_n[li]; lp[lnx], lp[lny], lp[lnz] = nv.x, nv.y, nv.z; li += 1
    res = bmesh.ops.bisect_plane(
        bm, geom=list(bm.verts)+list(bm.edges)+list(bm.faces), dist=1e-6,
        plane_co=Vector((0.0, 0.0, z_cut_ue * 0.01)), plane_no=Vector((0.0, 0.0, 1.0)),
        use_snap_center=False, clear_outer=True, clear_inner=False,
    )
    cut_edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    if cut_edges:
        fill = bmesh.ops.triangle_fill(bm, edges=cut_edges, use_beauty=True, use_dissolve=False)
        for g in fill.get("geom", []):
            if isinstance(g, bmesh.types.BMFace):
                g.material_index = cap_mat_idx; g.smooth = False
                if g.normal.z < 0.0: g.normal_flip()
                for lp in g.loops:
                    lp[lnx], lp[lny], lp[lnz] = 0.0, 0.0, 1.0
                    lp[uv0_l].uv = CAP_UV
                    if uv1_l is not None: lp[uv1_l].uv = CAP_UV
    ngons = [f for f in bm.faces if len(f.verts) > 3]
    if ngons: bmesh.ops.triangulate(bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
    sb = Vector((shift_ue[0]*0.01, -shift_ue[1]*0.01, shift_ue[2]*0.01))
    for v in bm.verts: v.co += sb
    out_n = []
    for f in bm.faces:
        f.smooth = True
        for lp in f.loops:
            vv = Vector((lp[lnx], lp[lny], lp[lnz]))
            out_n.append(vv.normalized() if vv.length > 1e-5 else f.normal.normalized())
    bm.loops.layers.float.remove(lnx); bm.loops.layers.float.remove(lny); bm.loops.layers.float.remove(lnz)
    bm.to_mesh(me); bm.free(); me.update(); me.normals_split_custom_set(out_n)


def append_mesh_parts(dst_ob, part_obs: list, mat_idx_list: list, uv_fill=CAP_UV):
    me = dst_ob.data; me.calc_loop_triangles()
    n_all = [Vector(n.vector).normalized() for n in me.corner_normals]
    bm = bmesh.new(); bm.from_mesh(me)
    uv0_m = bm.loops.layers.uv[0]; uv1_m = bm.loops.layers.uv[1] if len(bm.loops.layers.uv) > 1 else None
    for part_ob, midx in zip(part_obs, mat_idx_list):
        part_ob.data.calc_loop_triangles()
        n_all.extend([Vector(n.vector).normalized() for n in part_ob.data.corner_normals])
        bm_p = bmesh.new(); bm_p.from_mesh(part_ob.data)
        bm_p.verts.ensure_lookup_table()
        vmap = {v.index: bm.verts.new(v.co) for v in bm_p.verts}
        for face in bm_p.faces:
            nf = bm.faces.new([vmap[v.index] for v in face.verts])
            nf.material_index = midx; nf.smooth = True
            for lp in nf.loops:
                lp[uv0_m].uv = uv_fill
                if uv1_m is not None: lp[uv1_m].uv = uv_fill
        bm_p.free()
        bpy.data.objects.remove(part_ob, do_unlink=True)
    bm.to_mesh(me); bm.free(); me.update(); me.normals_split_custom_set(n_all)


def build_hidden_interlock_core(prefix: str, mat_name: str):
    """Hidden internal interlock tenons strictly inside EVERY rifle (including M16A2's 23.5 mm guard ear!):
    - Upward receiver tenon: `Z in [-0.18, +0.32]`, `±0.70`, `Y in [-2.68, -0.12]`.
    - Forward guard-ear tenon: `Z in [-2.12, -0.04]` (strictly above M16A2's -2.35 bottom!), `±0.78`, `Y in [-0.35, +0.16]`."""
    rings_up = [
        [(float(p[0]), float(p[1]), float(z)) for p in sample_tapered_d_2d(32, 0.70, 0.68, -2.68, -0.12, 0.10, 0.69)]
        for z in (-0.18, +0.02, +0.32)
    ]
    ob_up = build_lofted_solid_ue(f"{prefix}_tenon_up", rings_up, mat_name, crease_deg=34.0)
    rings_fwd = [
        [(float(p[0]), float(p[1]), float(z)) for p in sample_tapered_d_2d(24, 0.78, 0.76, -0.35, +0.16, 0.08, 0.08)]
        for z in (-2.12, -1.40, -0.70, -0.04)
    ]
    ob_fwd = build_lofted_solid_ue(f"{prefix}_tenon_fwd", rings_fwd, mat_name, crease_deg=34.0)
    return [ob_up, ob_fwd]


def sample_upper_body_uv(ob, mat_idx=0):
    uv_l = ob.data.uv_layers[0].data
    for poly in ob.data.polygons:
        if poly.material_index == mat_idx:
            zc = sum(ob.data.vertices[vi].co.z for vi in poly.vertices) / len(poly.vertices)
            if -0.022 < zc < -0.006:
                return tuple(uv_l[poly.loop_indices[0]].uv)
    return CAP_UV


def export_ue_bin(ob, out_path: Path, slot_names: list):
    me = ob.data; me.calc_loop_triangles()
    co_b = np.array([tuple(v.co) for v in me.vertices], dtype=np.float64)
    nn_b = np.array([tuple(n.vector) for n in me.corner_normals], dtype=np.float64)
    co_ue = co_b * np.array([100.0, -100.0, 100.0])
    nn_ue = nn_b * np.array([1.0, -1.0, 1.0])
    nn_ue = np.divide(nn_ue, np.maximum(np.linalg.norm(nn_ue, axis=1, keepdims=True), 1e-8))
    tris = np.array([tuple(f.vertices) for f in me.loop_triangles], dtype=np.int32)
    loops = np.array([tuple(f.loops) for f in me.loop_triangles], dtype=np.int32)
    mat_ids = np.array([int(f.material_index) for f in me.loop_triangles], dtype=np.int32)
    _, inv, counts = np.unique(np.sort(tris, axis=1), axis=0, return_inverse=True, return_counts=True)
    keep = counts[inv] == 1
    tris = tris[keep]; loops = loops[keep]; mat_ids = mat_ids[keep]
    uv0_raw = np.array([tuple(u.uv) for u in me.uv_layers[0].data], dtype=np.float32); uv0_raw[:,1] = 1.0 - uv0_raw[:,1]
    uv0 = uv0_raw[loops]
    uv1_raw = np.array([tuple(u.uv) for u in me.uv_layers[1].data], dtype=np.float32) if len(me.uv_layers)>1 else uv0_raw
    if len(me.uv_layers)>1: uv1_raw[:,1] = 1.0 - uv1_raw[:,1]
    uv1 = uv1_raw[loops]
    head = {"name": ob.name, "file": out_path.name, "slots": slot_names,
            "vertices": int(len(co_ue)), "triangles": int(len(tris)), "uv_sets": 2,
            "bbox_min_cm": [round(float(x),3) for x in co_ue.min(axis=0)],
            "bbox_max_cm": [round(float(x),3) for x in co_ue.max(axis=0)]}
    with out_path.open("wb") as fp:
        fp.write((json.dumps(head) + "\n").encode("utf-8"))
        co_ue.astype(np.float32).tofile(fp); tris.astype(np.int32).tofile(fp)
        nn_ue[loops].astype(np.float32).tofile(fp); uv0.astype(np.float32).tofile(fp)
        uv1.astype(np.float32).tofile(fp); mat_ids.astype(np.int32).tofile(fp)
    print(f"  EXPORTED {out_path.name:36s} tris={len(tris):6d} bbox={head['bbox_min_cm']}..{head['bbox_max_cm']}", flush=True)
    return head


def load_source_grip_fbx(fbx_path: str, name: str):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=fbx_path, use_anim=False)
    ob = max([o for o in bpy.data.objects if o not in before and o.type == "MESH"], key=lambda o: len(o.data.vertices))
    ob.name = name
    bpy.context.view_layer.objects.active = ob
    for o in bpy.data.objects: o.select_set(False)
    ob.select_set(True); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    co = np.array([tuple(v.co) for v in ob.data.vertices])
    if (co[:,2].max() - co[:,2].min()) > 2.0:
        for v in ob.data.vertices: v.co *= 0.01
        ob.data.update()
    if len(ob.data.uv_layers) == 0:
        ob.data.uv_layers.new(name="UVMap")
    if len(ob.data.uv_layers) < 2:
        u0 = np.array([tuple(x.uv) for x in ob.data.uv_layers[0].data], dtype=np.float32)
        ob.data.uv_layers.new(name="UVMap_Aux").data.foreach_set("uv", u0.ravel())
    return ob


def make_standard_grip_deformer(z_neck_bot=-3.20, z_front_bot=-4.25, pull_front_below=None):
    """Standard 100% organic C² UGR-2 Semicircular Tapered-D grip deformer (ZERO external blocks!)."""
    def deform(pts):
        out = pts.copy()
        # 1) Flatten protruding front nose onto Y = +0.01 along guard ear
        tz_front = smoothstep_np(z_front_bot, -3.35, pts[:,2])
        out[:,1] -= np.maximum(0.0, pts[:,1] - 0.01) * tz_front
        # Optional: gently seat recessed upper-front corner tightly against Y = +0.01 (e.g. Balanced / Argent)
        if pull_front_below is not None:
            y_thr, z_lo, z_hi = pull_front_below
            w_p = smoothstep_np(y_thr, -0.05, out[:,1]) * smoothstep_np(z_lo, z_hi, pts[:,2])
            gap = np.maximum(0.0, 0.01 - out[:,1])
            out[:,1] += gap * w_p * 0.85
        # 2) Converge upper neck smoothly into exact Semicircular Tapered-D cross-section
        tz_neck = smoothstep_np(z_neck_bot, -0.02, pts[:,2])
        cl_top  = clamp_xy_to_tapered_d(out[:,:2], hw_rear=L_HW_REAR, hw_front=L_HW_FRONT, y_rear=L_Y_REAR, y_front=+0.01, r_front=0.10, r_rear=L_R_REAR)
        out[:,0] = out[:,0]*(1.0 - tz_neck) + cl_top[:,0]*tz_neck
        out[:,1] = out[:,1]*(1.0 - tz_neck) + cl_top[:,1]*tz_neck
        # 3) Strictly taper front seam width into ±0.94 cm (18.8 mm) -> zero bulge past 19.0 mm guard ear!
        tf_zone = smoothstep_np(-1.35, -0.06, out[:,1]) * smoothstep_np(z_front_bot, -3.35, pts[:,2])
        out[:,0] = out[:,0]*(1.0 - tf_zone) + np.clip(out[:,0], -L_HW_FRONT, L_HW_FRONT)*tf_zone
        return out
    return deform


# ==============================================================================
# 1. BUILD ALL 6 UNIVERSAL UGR-2 GRIPS (CLASS-A C² SMOOTH CONFORMAL — ZERO CLIP!)
# ==============================================================================
def _get_co_ue(ob):
    co = np.array([tuple(v.co) for v in ob.data.vertices], dtype=np.float64)
    return np.column_stack([co[:,0]*100.0, -co[:,1]*100.0, co[:,2]*100.0])


def build_all6_ugr2_grips():
    grips_reg = {}
    UE_GRIP_DIR = "/Game/Weapons/RearGripUGR2/Grips"

    # 1) PHANTOM-SL (Class-A C² conformal: 0 >60° errors, crisp CNC chamfers, zero overhang!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    d = np.load(PHANTOM_WORK / "low.npz"); mk = np.load(PHANTOM_WORK / "mikk.npz"); uv = np.load(PHANTOM_WORK / "uv.npy")
    me = bpy.data.meshes.new("SM_UGR2_PhantomSL")
    me.from_pydata((d["p"].astype(np.float64)*0.001).tolist(), [], d["f"].astype(np.int32).tolist())
    me.materials.append(bpy.data.materials.new("M_PhantomSL_PBR"))
    me.materials.append(bpy.data.materials.new("M_PhantomSL_Hardware"))
    me.polygons.foreach_set("material_index", [0]*len(d["f"])); me.polygons.foreach_set("use_smooth", [True]*len(d["f"]))
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.ascontiguousarray(uv, dtype=np.float32).ravel())
    me.uv_layers.new(name="UVMap_Aux").data.foreach_set("uv", np.ascontiguousarray(uv, dtype=np.float32).ravel())
    nf = mk["n"].astype(np.float64).reshape(-1, 3)
    nf = (nf / np.maximum(np.linalg.norm(nf, axis=1, keepdims=True), 1e-8)).astype(np.float32)
    me.update(); me.normals_split_custom_set(nf.tolist())
    ob = bpy.data.objects.new("SM_UGR2_PhantomSL", me); bpy.context.collection.objects.link(ob)
    slice_top_and_shift(ob, 1.928, (0.0, -2.02, -1.92), cap_mat_idx=1)
    deform, _ = make_c2_conformal_grip_deformer(
        _get_co_ue(ob), z_blend_bot=-4.20, z_ear_bot=-3.70, z_env_lo=-1.80, front_x_taper_blend=1.0
    )
    apply_jacobian_deform_ue(ob, deform)
    append_mesh_parts(ob, build_hidden_interlock_core("_ph", "M_PhantomSL_Hardware"), [1, 1], uv_fill=CAP_UV)
    meta = export_ue_bin(ob, MESH_DIR / "SM_UGR2_PhantomSL.bin", ["M_PhantomSL_PBR", "M_PhantomSL_Hardware"])
    grips_reg["phantom_reargrip"] = {
        "bin": "SM_UGR2_PhantomSL.bin", "ue": f"{UE_GRIP_DIR}/SM_UGR2_PhantomSL",
        "materials": [
            ("M_PhantomSL_PBR",      "/Game/Weapons/PhantomRearGripV2_20261224/Materials/M_PhantomSL_PBR"),
            ("M_PhantomSL_Hardware", "/Game/Weapons/PhantomRearGripV2_20261224/Materials/M_PhantomSL_Hardware"),
        ], "meta": meta,
    }

    # 2) Stable Anti-Slip (Shift Y=-3.055 so flat front aligns naturally to Y=0; zero cheek dent, 0 >60° errors!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = load_source_grip_fbx(MAN["grips"]["stable"]["fbx_path"], "SM_UGR2_StableAntiSlip")
    slice_top_and_shift(ob, 1.928, (0.0, -3.055, -1.92), cap_mat_idx=0)
    taubin_fair_upper_collar_ue(
        ob, z_lo_ue=-3.10, z_hi_ue=-0.18, y_min_ue=-3.50, y_max_ue=-0.25,
        iterations=14, lam=0.40, mu=-0.41, recompute_normals_crease_deg=44.0,
    )
    deform, _ = make_c2_conformal_grip_deformer(
        _get_co_ue(ob), z_blend_bot=-5.20, z_ear_bot=-3.45, front_x_taper_blend=1.0
    )
    apply_jacobian_deform_ue(ob, deform)
    recompute_clean_collar_normals(ob, z_lo_ue=-4.80, crease_deg=42.0)
    uv_s = sample_upper_body_uv(ob, 0)
    append_mesh_parts(ob, build_hidden_interlock_core("_st", "MI_StableRearGrip_PBR"), [0, 0], uv_fill=uv_s)
    meta = export_ue_bin(ob, MESH_DIR / "SM_UGR2_StableAntiSlip.bin", ["MI_StableRearGrip_PBR", "M_StableRearGrip_Hardware"])
    grips_reg["stable_antislip_reargrip"] = {
        "bin": "SM_UGR2_StableAntiSlip.bin", "ue": f"{UE_GRIP_DIR}/SM_UGR2_StableAntiSlip",
        "materials": [(m["slot"], m["mat"].split(".")[0]) for m in MAN["grips"]["stable"]["materials"]],
        "meta": meta,
    }

    # 3) Balanced Rear Grip:
    #    - Strip obsolete M4 Seam20260914 collar shim (slot 1)!
    #    - Slice cleanly at Z=+1.50 & align dead-vertical front face Y=+2.31 onto Y=0.00!
    #    - Two-stage Laplacian + Taubin fairing removes lumpy source cheek while keeping crisp ribs!
    #    - Class-A C² smooth conformal UGR-2 remap (zero wall-crushing, zero S-wave twist)!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = load_source_grip_fbx(MAN["grips"]["balanced"]["fbx_path"], "SM_UGR2_Balanced")
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index == 1], context="FACES")
    bm.to_mesh(ob.data); bm.free(); ob.data.update()
    slice_top_and_shift(ob, 1.500, (0.0, -2.305, -1.492), cap_mat_idx=0)
    def protect_bal_ribs(co_ue):
        m_ribs_f = 1.0 - (1.0 - smootherstep5(-2.40, -2.05, co_ue[:, 2])) * smootherstep5(-0.95, -0.55, co_ue[:, 1])
        m_ribs_r = 1.0 - (1.0 - smootherstep5(-2.15, -1.75, co_ue[:, 2])) * (1.0 - smootherstep5(-2.85, -2.35, co_ue[:, 1]))
        m_hole   = 1.0 - smootherstep5(-0.92, -0.55, co_ue[:, 1]) * (1.0 - smootherstep5(0.72, 0.92, np.abs(co_ue[:, 0])))
        return m_ribs_f * m_ribs_r * m_hole

    taubin_fair_upper_collar_ue(
        ob, z_lo_ue=-2.50, z_hi_ue=-0.02, y_min_ue=-4.65, y_max_ue=-0.05,
        iterations=12, lam=0.26, mu=0.0, protect_ribs_fn=protect_bal_ribs,
        recompute_normals_crease_deg=46.0,
    )
    taubin_fair_upper_collar_ue(
        ob, z_lo_ue=-2.50, z_hi_ue=-0.02, y_min_ue=-4.65, y_max_ue=-0.05,
        iterations=64, lam=0.48, mu=-0.49, protect_ribs_fn=protect_bal_ribs,
        recompute_normals_crease_deg=46.0,
    )
    deform, _ = make_c2_conformal_grip_deformer(
        _get_co_ue(ob), z_blend_bot=-3.80, z_ear_bot=-3.45, z_env_lo=-0.95, front_x_taper_blend=1.0
    )
    apply_jacobian_deform_ue(ob, deform)
    recompute_clean_collar_normals(ob, z_lo_ue=-3.80, crease_deg=46.0)
    uv_s = sample_upper_body_uv(ob, 0)
    append_mesh_parts(ob, build_hidden_interlock_core("_bal", "M_BalancedRearGrip"), [0, 0], uv_fill=uv_s)
    slots_bal = [m["slot"] for m in MAN["grips"]["balanced"]["materials"]]
    meta = export_ue_bin(ob, MESH_DIR / "SM_UGR2_Balanced.bin", slots_bal)
    grips_reg["balanced_reargrip"] = {
        "bin": "SM_UGR2_Balanced.bin", "ue": f"{UE_GRIP_DIR}/SM_UGR2_Balanced",
        "materials": [(m["slot"], m["mat"].split(".")[0]) for m in MAN["grips"]["balanced"]["materials"]],
        "meta": meta,
    }

    # 4) HK416 Tactical Rear Grip (0 >30°, 0 >60°, 0 slivers!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = load_source_grip_fbx(MAN["grips"]["hk416_tactical"]["fbx_path"], "SM_UGR2_HK416Tactical")
    slice_top_and_shift(ob, 2.040, (0.0, -2.275, -2.032), cap_mat_idx=0)
    deform, _ = make_c2_conformal_grip_deformer(
        _get_co_ue(ob), z_blend_bot=-4.60, z_ear_bot=-3.45, front_x_taper_blend=1.0
    )
    apply_jacobian_deform_ue(ob, deform)
    recompute_clean_collar_normals(ob, z_lo_ue=-4.20, crease_deg=42.0)
    uv_s = sample_upper_body_uv(ob, 0)
    append_mesh_parts(ob, build_hidden_interlock_core("_hk", "M_HK416_Lower_body"), [0, 0], uv_fill=uv_s)
    slots_hk = [m["slot"] for m in MAN["grips"]["hk416_tactical"]["materials"]]
    meta = export_ue_bin(ob, MESH_DIR / "SM_UGR2_HK416Tactical.bin", slots_hk)
    grips_reg["hk416_reargrip"] = {
        "bin": "SM_UGR2_HK416Tactical.bin", "ue": f"{UE_GRIP_DIR}/SM_UGR2_HK416Tactical",
        "materials": [(m["slot"], m["mat"].split(".")[0]) for m in MAN["grips"]["hk416_tactical"]["materials"]],
        "meta": meta,
    }

    # 5) QBZ-191 Obsidian Grip (Z=+1.86 solid cut below tray floor -> zero curled rim, dead-straight orange strip!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = load_source_grip_fbx(MAN["grips"]["qbz_obsidian"]["fbx_path"], "SM_UGR2_QBZ191_Obsidian")
    slice_top_and_shift(ob, 1.860, (-0.07, -1.445, -1.852), cap_mat_idx=0)
    taubin_fair_upper_collar_ue(
        ob, z_lo_ue=-2.25, z_hi_ue=-0.08, y_min_ue=-3.25, y_max_ue=-0.40,
        iterations=18, lam=0.42, mu=-0.43, recompute_normals_crease_deg=42.0,
    )
    deform, _ = make_c2_conformal_grip_deformer(
        _get_co_ue(ob), z_blend_bot=-4.40, z_ear_bot=-3.45, z_env_lo=-0.85, front_x_taper_blend=1.0
    )
    apply_jacobian_deform_ue(ob, deform)
    recompute_clean_collar_normals(ob, z_lo_ue=-3.80, crease_deg=42.0)
    uv_s = sample_upper_body_uv(ob, 0)
    append_mesh_parts(ob, build_hidden_interlock_core("_obs", "M_Obsidian_C"), [0, 0], uv_fill=uv_s)
    slots_obs = [m["slot"] for m in MAN["grips"]["qbz_obsidian"]["materials"]]
    meta = export_ue_bin(ob, MESH_DIR / "SM_UGR2_QBZ191_Obsidian.bin", slots_obs)
    grips_reg["qbz191_obsidian_grip"] = {
        "bin": "SM_UGR2_QBZ191_Obsidian.bin", "ue": f"{UE_GRIP_DIR}/SM_UGR2_QBZ191_Obsidian",
        "materials": [(m["slot"], m["mat"].split(".")[0]) for m in MAN["grips"]["qbz_obsidian"]["materials"]],
        "meta": meta,
    }

    # 6) QBZ-191 Argent Grip (0 >30°, 0 >60°, zero waist pinch!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = load_source_grip_fbx(MAN["grips"]["qbz_argent"]["fbx_path"], "SM_UGR2_QBZ191_Argent")
    slice_top_and_shift(ob, 2.520, (-0.07, -1.415, -2.512), cap_mat_idx=0)
    deform, _ = make_c2_conformal_grip_deformer(
        _get_co_ue(ob), z_blend_bot=-4.50, z_ear_bot=-3.45, front_x_taper_blend=1.0
    )
    apply_jacobian_deform_ue(ob, deform)
    recompute_clean_collar_normals(ob, z_lo_ue=-4.00, crease_deg=42.0)
    uv_s = sample_upper_body_uv(ob, 0)
    append_mesh_parts(ob, build_hidden_interlock_core("_arg", "M_Argent_C"), [0, 0], uv_fill=uv_s)
    slots_arg = [m["slot"] for m in MAN["grips"]["qbz_argent"]["materials"]]
    meta = export_ue_bin(ob, MESH_DIR / "SM_UGR2_QBZ191_Argent.bin", slots_arg)
    grips_reg["qbz191_argent_grip"] = {
        "bin": "SM_UGR2_QBZ191_Argent.bin", "ue": f"{UE_GRIP_DIR}/SM_UGR2_QBZ191_Argent",
        "materials": [(m["slot"], m["mat"].split(".")[0]) for m in MAN["grips"]["qbz_argent"]["materials"]],
        "meta": meta,
    }

    return grips_reg


# ==============================================================================
# 2. SURGICALLY APPLY UGR-2 TO ALL 18 RIFLE SKELETAL MESHES!
# ==============================================================================
def modify_rifle_skeletal_mesh(spec: dict):
    key = spec["key"]; info = MAN["rifles"][key]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.import_scene.fbx(filepath=info["fbx_path"], use_anim=False)

    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    ob  = max([o for o in bpy.data.objects if o.type == "MESH"], key=lambda o: len(o.data.vertices))
    me  = ob.data
    n_sk_before = len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0

    bm_wpn = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
    loc_w, rot_w, scl_w = bm_wpn.decompose()
    wpn_ortho = rot_w.to_matrix().to_4x4(); wpn_ortho.translation = loc_w
    ob_to_wpn = wpn_ortho.inverted() @ ob.matrix_world
    wpn_to_ob = ob_to_wpn.inverted()

    vg_idx = {g.name: g.index for g in ob.vertex_groups}
    wr_i = vg_idx["WPN_root"]; wt_i = vg_idx.get("WPN_Trigger", -1)

    pts_ue = np.zeros((len(me.vertices), 3), dtype=np.float64)
    is_wr  = np.zeros(len(me.vertices), dtype=bool)
    is_wt  = np.zeros(len(me.vertices), dtype=bool)
    for v in me.vertices:
        pl = ob_to_wpn @ v.co
        pts_ue[v.index] = (pl.x*100.0, -pl.y*100.0, pl.z*100.0)
        for g in v.groups:
            if g.weight > 0.5:
                if g.group == wr_i: is_wr[v.index] = True
                elif g.group == wt_i: is_wt[v.index] = True

    fg_mats = {x[0] for x in AUD["rifles"][key]["fg"]["slots"]}
    del_rule = spec.get("delete_old_guard")
    keep_blade = spec.get("protect_blade_box")

    def face_is_old_guard(poly):
        if del_rule is None: return False
        vs = list(poly.vertices)
        if not all(is_wr[vi] for vi in vs): return False
        if any(is_wt[vi] for vi in vs): return False
        if poly.material_index in fg_mats: return False
        fc = pts_ue[vs].mean(axis=0)
        if keep_blade is not None:
            bx0, bx1, by0, by1, bz0, bz1 = keep_blade
            if (bx0 <= fc[0] <= bx1) and (by0 <= fc[1] <= by1) and (bz0 <= fc[2] <= bz1):
                return False
        return (del_rule["y_min"] <= fc[1] <= del_rule["y_max"]
                and fc[2] <= del_rule["z_max"]
                and abs(fc[0]) <= del_rule["x_abs_max"])

    old_guard_faces = set()
    recv_verts_bvh = [Vector((float(x), float(y), float(z))) for x, y, z in pts_ue]
    recv_polys_bvh = []
    for p in me.polygons:
        if face_is_old_guard(p):
            old_guard_faces.add(p.index)
        elif p.material_index not in fg_mats and all(is_wr[vi] for vi in p.vertices) and not any(is_wt[vi] for vi in p.vertices):
            vs = list(p.vertices)
            if len(vs) == 3: recv_polys_bvh.append(tuple(vs))
            elif len(vs) == 4:
                recv_polys_bvh.append((vs[0], vs[1], vs[2])); recv_polys_bvh.append((vs[0], vs[2], vs[3]))
    recv_bvh = BVHTree.FromPolygons(recv_verts_bvh, recv_polys_bvh) if recv_polys_bvh else None

    tex_info = None
    if spec.get("keep_original_guard"):
        new_parts = []
    else:
        g_ob, tex_info = build_refined_ugr2_guard_and_bake(
            spec, recv_bvh, sample_tapered_d_2d, L_HW_REAR, L_HW_FRONT, L_Y_REAR
        )
        new_parts = [g_ob]
    ugr_mat_idx = None
    if new_parts:
        ugr_mat = bpy.data.materials.get(spec["mat_name"]) or bpy.data.materials.new(spec["mat_name"])
        me.materials.append(ugr_mat); ugr_mat_idx = len(me.materials) - 1

    bm = bmesh.new(); bm.from_mesh(me)
    bm.faces.ensure_lookup_table(); bm.verts.ensure_lookup_table()
    dvert_lay = bm.verts.layers.deform.verify()
    uv_layers = list(bm.loops.layers.uv); sk_layers = list(bm.verts.layers.shape)

    # Optional surgical rear-tang tuck
    tucked_verts = 0
    tuck_cfg = spec.get("tuck_rear_tang")
    if tuck_cfg:
        m_t = np.array(spec["mount"]["t"], dtype=np.float64)
        fg_vert_set = {vi for p in me.polygons if p.material_index in fg_mats for vi in p.vertices}
        y_target = tuck_cfg["y_target"]; y_from = tuck_cfg["y_from"]; z_max_t = tuck_cfg["z_max"]
        for v in bm.verts:
            vi = v.index
            if vi in fg_vert_set or not is_wr[vi] or is_wt[vi]: continue
            ux, uy, uz = pts_ue[vi, 0] - m_t[0], pts_ue[vi, 1] - m_t[1], pts_ue[vi, 2] - m_t[2]
            if -3.85 <= uy <= y_from and -0.08 <= uz <= z_max_t and abs(ux) <= 1.25:
                wz = 1.0 - float(smoothstep_np(0.18, z_max_t, uz))
                wy = 1.0 - float(smoothstep_np(-3.55, y_from, uy))
                w  = wz * wy
                if w > 1e-4:
                    shift_y = (y_target - (-3.55)) * w
                    new_ob  = wpn_to_ob @ Vector((pts_ue[vi, 0]*0.01, -(pts_ue[vi, 1]+shift_y)*0.01, pts_ue[vi, 2]*0.01))
                    delta   = new_ob - v.co
                    v.co    = new_ob
                    for skl in sk_layers: v[skl] = v[skl] + delta
                    tucked_verts += 1

    # Surgical Class-A C² smooth conformal convergence of built-in STOCK ("标准") factory rear grip (ZERO hard clip!)
    stock_verts = 0
    stk_cfg = spec.get("converge_stock_grip")
    if stk_cfg and fg_mats:
        m_t = np.array(spec["mount"]["t"], dtype=np.float64)
        m_s = np.array(spec["mount"]["s"], dtype=np.float64)
        fg_vert_list = sorted({vi for p in me.polygons if p.material_index in fg_mats for vi in p.vertices if not is_wt[vi]})
        if fg_vert_list:
            loc_pts = np.zeros((len(fg_vert_list), 3), dtype=np.float64)
            for idx_f, vi in enumerate(fg_vert_list):
                loc_pts[idx_f, 0] = (pts_ue[vi, 0] - m_t[0]) / m_s[0]
                loc_pts[idx_f, 1] = (pts_ue[vi, 1] - m_t[1]) / m_s[1]
                loc_pts[idx_f, 2] = (pts_ue[vi, 2] - m_t[2]) / m_s[2]

            mode_stk    = stk_cfg.get("mode", "full_d")
            z_top_max   = stk_cfg.get("z_top_max", 0.010)
            z_blend_bot = stk_cfg.get("z_blend_bot", -4.50)
            z_guard_loc = spec.get("guard_z_bot", -3.43)
            y_rear_stk  = stk_cfg.get("y_rear", L_Y_REAR)
            r_rear_stk  = stk_cfg.get("r_rear", L_R_REAR)
            hw_rear_stk = stk_cfg.get("hw_rear", L_HW_REAR)
            z_lift_top  = stk_cfg.get("z_lift_top", 0.0)

            out_pts = loc_pts.copy()
            if mode_stk == "akm_wood":
                # ZERO local front Y-yank (eliminates the front split cleft completely!):
                # Pure smooth C² proportional X-taper along the guard ear + optional top Z seat lift for AEGIS/FireLance!
                wz = smootherstep5(-4.80, -0.02, loc_pts[:, 2])
                w_front = smootherstep5(-3.20, -0.10, loc_pts[:, 1]) * smootherstep5(z_guard_loc - 1.25, z_guard_loc + 0.35, loc_pts[:, 2])
                wx_eff = 1.0 - (1.0 - wz * 0.72) * (1.0 - w_front)
                # Natural AKM wood grip half-width is ±1.53 cm -> proportionally scale to ±0.94 cm along ear
                hw_nat = max(1.0, float(np.percentile(np.abs(loc_pts[loc_pts[:, 2] > -1.5, 0]), 99.5)))
                sx_tgt = min(1.0, L_HW_FRONT / hw_nat)
                out_pts[:, 0] = loc_pts[:, 0] * (1.0 - wx_eff + wx_eff * sx_tgt)
                if abs(z_lift_top) > 1e-4:
                    out_pts[:, 2] = loc_pts[:, 2] + z_lift_top * smootherstep5(-2.80, -0.02, loc_pts[:, 2])
            elif mode_stk == "a762_sleek":
                # Keep A762's iconic long sleek backstrap untouched; smoothly scale X proportionally into ±0.94..1.04!
                wz = smootherstep5(-4.60, -0.02, loc_pts[:, 2])
                w_front = smootherstep5(-2.60, -0.10, loc_pts[:, 1]) * smootherstep5(z_guard_loc - 1.25, z_guard_loc + 0.35, loc_pts[:, 2])
                wx_eff = 1.0 - (1.0 - wz) * (1.0 - w_front)
                hw_nat = max(1.0, float(np.percentile(np.abs(loc_pts[loc_pts[:, 2] > -1.2, 0]), 99.5)))
                sx_front = min(1.0, L_HW_FRONT / hw_nat)
                sx_mid   = min(1.0, L_HW_REAR / hw_nat)
                u_f = smootherstep5(-2.80, -0.10, loc_pts[:, 1])
                sx_loc = sx_mid * (1.0 - u_f) + sx_front * u_f
                out_pts[:, 0] = loc_pts[:, 0] * (1.0 - wx_eff + wx_eff * sx_loc)
            else:
                # Full Class-A C² smooth conformal diffeomorphism (M4A1 / HK416 / M16A2 / QBZ-191 — ZERO np.clip!)
                # First softly compress any Z > z_top_max over a smooth 1.4 cm zone so top rings never fold!
                z_max_nat = float(loc_pts[:, 2].max())
                if z_max_nat > z_top_max + 0.004:
                    z_anchor = -1.60
                    sz_top = (z_top_max - z_anchor) / max(z_max_nat - z_anchor, 0.5)
                    wz_z = smootherstep5(z_anchor, z_max_nat, loc_pts[:, 2])
                    out_pts[:, 2] = loc_pts[:, 2] * (1.0 - wz_z) + (z_anchor + (loc_pts[:, 2] - z_anchor) * sz_top) * wz_z
                deform_stk, _ = make_c2_conformal_grip_deformer(
                    out_pts,
                    z_blend_bot=z_blend_bot,
                    z_ear_bot=z_guard_loc,
                    z_env_lo=max(z_guard_loc * 0.45, -1.10),
                    hw_rear=hw_rear_stk,
                    hw_front=L_HW_FRONT,
                    y_rear=y_rear_stk,
                    y_front_tgt=+0.025,
                    r_rear=r_rear_stk,
                    fit_rear_tight=stk_cfg.get("fit_rear_tight", True),
                    front_x_taper_blend=1.0,
                )
                out_pts = deform_stk(out_pts)

            for idx_f, vi in enumerate(fg_vert_list):
                nx, ny, nz = float(out_pts[idx_f, 0]), float(out_pts[idx_f, 1]), float(out_pts[idx_f, 2])
                ux, uy, uz = float(loc_pts[idx_f, 0]), float(loc_pts[idx_f, 1]), float(loc_pts[idx_f, 2])
                if abs(nx - ux) > 1e-4 or abs(ny - uy) > 1e-4 or abs(nz - uz) > 1e-4:
                    v = bm.verts[vi]
                    new_ue = (nx * m_s[0] + m_t[0], ny * m_s[1] + m_t[1], nz * m_s[2] + m_t[2])
                    new_ob = wpn_to_ob @ Vector((new_ue[0]*0.01, -new_ue[1]*0.01, new_ue[2]*0.01))
                    delta  = new_ob - v.co
                    v.co   = new_ob
                    for skl in sk_layers: v[skl] = v[skl] + delta
                    stock_verts += 1

    del_faces = [bm.faces[fi] for fi in old_guard_faces if fi < len(bm.faces)]
    if del_faces: bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    added_faces = 0
    for part_ob in new_parts:
        pme = part_ob.data; pme.calc_loop_triangles()
        puv = pme.uv_layers[0].data if len(pme.uv_layers) else None
        vmap = {}
        for vi, pv in enumerate(pme.vertices):
            co_ob = wpn_to_ob @ pv.co
            nv = bm.verts.new(co_ob); nv[dvert_lay][wr_i] = 1.0
            for skl in sk_layers: nv[skl] = co_ob
            vmap[vi] = nv
        for poly in pme.polygons:
            try:
                nf = bm.faces.new([vmap[vi] for vi in poly.vertices])
                nf.material_index = ugr_mat_idx; nf.smooth = poly.use_smooth
                for lp, li in zip(nf.loops, poly.loop_indices):
                    uv_val = puv[li].uv if puv is not None else CAP_UV
                    for uvl in uv_layers: lp[uvl].uv = uv_val
                added_faces += 1
            except ValueError:
                pass
        bpy.data.objects.remove(part_ob, do_unlink=True)

    bm.to_mesh(me); bm.free(); me.update()
    n_sk_after = len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0
    assert n_sk_after == n_sk_before, f"SHAPE KEY LOSS on {key}: {n_sk_after} != {n_sk_before}!"

    for o in bpy.data.objects: o.select_set(False)
    arm.select_set(True); ob.select_set(True)
    bpy.context.view_layer.objects.active = arm
    fbx_out = FBX_OUT_DIR / f"{key}_ugr2.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out), use_selection=True, object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False, mesh_smooth_type="FACE", add_leaf_bones=False,
        bake_anim=False, use_tspace=True, axis_forward="-Y", axis_up="Z",
    )
    print(f"  RIFLE {key:19s}: del={len(del_faces):4d} add={added_faces:4d} tuck={tucked_verts:3d} stk={stock_verts:4d} sk={n_sk_after}/{n_sk_before} mats={len(me.materials)}", flush=True)

    # Export unmodified AKM magazine preview mesh for offline D3D12 verification
    if key == "akm_factory":
        bm_mag = bmesh.new(); bm_mag.from_mesh(me)
        non_mag = [f for f in bm_mag.faces if f.material_index != 0]
        if non_mag: bmesh.ops.delete(bm_mag, geom=non_mag, context="FACES")
        for v in bm_mag.verts: v.co = ob_to_wpn @ v.co
        bmesh.ops.triangulate(bm_mag, faces=list(bm_mag.faces), quad_method="BEAUTY", ngon_method="BEAUTY")
        me_mag = bpy.data.meshes.new("SM_AKM_IdleMag_Preview")
        bm_mag.to_mesh(me_mag); bm_mag.free()
        me_mag.materials.clear()
        me_mag.materials.append(bpy.data.materials.new("MI_AKM_R01_magazine_be97ccbfab"))
        me_mag.polygons.foreach_set("material_index", [0]*len(me_mag.polygons))
        me_mag.update()
        ob_mag = bpy.data.objects.new("SM_AKM_IdleMag_Preview", me_mag); bpy.context.collection.objects.link(ob_mag)
        export_ue_bin(ob_mag, MESH_DIR / "SM_AKM_IdleMag_Preview.bin", ["MI_AKM_R01_magazine_be97ccbfab"])
        bpy.data.objects.remove(ob_mag, do_unlink=True)

    # Export unmodified A762 magazine preview mesh for offline D3D12 verification
    if key == "a762_factory":
        bm_mag = bmesh.new(); bm_mag.from_mesh(me)
        non_mag = [f for f in bm_mag.faces if f.material_index != 5]
        if non_mag: bmesh.ops.delete(bm_mag, geom=non_mag, context="FACES")
        for v in bm_mag.verts: v.co = ob_to_wpn @ v.co
        bmesh.ops.triangulate(bm_mag, faces=list(bm_mag.faces), quad_method="BEAUTY", ngon_method="BEAUTY")
        me_mag = bpy.data.meshes.new("SM_A762_IdleMag_Preview")
        bm_mag.to_mesh(me_mag); bm_mag.free()
        me_mag.materials.clear()
        me_mag.materials.append(bpy.data.materials.new("MI_A762V2_Magazine"))
        me_mag.polygons.foreach_set("material_index", [0]*len(me_mag.polygons))
        me_mag.update()
        ob_mag = bpy.data.objects.new("SM_A762_IdleMag_Preview", me_mag); bpy.context.collection.objects.link(ob_mag)
        export_ue_bin(ob_mag, MESH_DIR / "SM_A762_IdleMag_Preview.bin", ["MI_A762V2_Magazine"])
        bpy.data.objects.remove(ob_mag, do_unlink=True)

    return {
        "key": key, "ue_path": info["ue_path"], "skeleton": info["skeleton"],
        "lod_settings": info["lod_settings"], "fbx_out": str(fbx_out),
        "expected_morphs": n_sk_before, "expected_bones": info["num_bones"],
        "mat_name": spec.get("mat_name", ""), "guard_style": spec.get("guard_style", ""),
        "tex_info": tex_info, "mount": spec["mount"],
        "del_old_guard_faces": len(del_faces), "added_ugr2_faces": added_faces,
    }


# ==============================================================================
# 3. UPGRADE BOTH FIRELANCE EXTERIORS (`SM_AKM_RedRidge_Exterior` & `SM_AKM_RedRidge_OpticClear`)
# ==============================================================================
def modify_firelance_exterior(fbx_path: str, ue_path: str, bin_name: str, force_rebake: bool = True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = load_source_grip_fbx(fbx_path, Path(bin_name).stem)
    me = ob.data; me.calc_loop_triangles()

    pts_ue = np.array([(v.co.x*100.0, -v.co.y*100.0, v.co.z*100.0) for v in me.vertices], dtype=np.float64)
    # Protect real curved FireLance trigger blade (Z >= -1.48) while wiping the Z=-1.90..-1.55 floor shard!
    del_idx = set()
    recv_verts = [Vector((float(x), float(y), float(z))) for x, y, z in pts_ue]
    recv_polys = []
    for p in me.polygons:
        vs = list(p.vertices)
        fc = pts_ue[vs].mean(axis=0)
        is_blade = (-0.49 <= fc[0] <= 0.49) and (1.15 <= fc[1] <= 3.95) and (-1.48 <= fc[2] <= 1.20)
        is_old_guard_or_skirt = (not is_blade) and (-4.15 <= fc[1] <= 5.15) and (fc[2] <= 0.76) and (abs(fc[0]) <= 1.62)
        if is_old_guard_or_skirt:
            del_idx.add(p.index)
        else:
            if len(vs) == 3: recv_polys.append(tuple(vs))
            elif len(vs) == 4: recv_polys.append((vs[0], vs[1], vs[2])); recv_polys.append((vs[0], vs[2], vs[3]))
    recv_bvh = BVHTree.FromPolygons(recv_verts, recv_polys)

    fl_spec = {
        "key": Path(bin_name).stem, "guard_arch": "ar_billet", "force_rebake": force_rebake,
        "guard_style": "akm_firelance", "tex_key": "akm_firelance", "mat_name": "MI_UGR2_AKM_FireLance",
        "mount": compose_mount(+0.08, -0.35, +0.84, sx=1.00, sy=1.00, sz=1.00),
        "guard_y_front": 5.45, "guard_z_top": 0.42, "guard_z_bot": -3.43, "seal_ceiling": True,
    }
    g_ob, tex_info = build_refined_ugr2_guard_and_bake(fl_spec, recv_bvh, sample_tapered_d_2d, L_HW_REAR, L_HW_FRONT, L_Y_REAR)

    me.calc_loop_triangles()
    orig_n = [Vector(n.vector).normalized() for n in me.corner_normals]
    bm = bmesh.new(); bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    lnx = bm.loops.layers.float.new("cnx"); lny = bm.loops.layers.float.new("cny"); lnz = bm.loops.layers.float.new("cnz")
    li = 0
    for f in bm.faces:
        for lp in f.loops:
            nv = orig_n[li]; lp[lnx], lp[lny], lp[lnz] = nv.x, nv.y, nv.z; li += 1
    del_faces = [bm.faces[fi] for fi in del_idx if fi < len(bm.faces)]
    if del_faces: bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    ugr_mat = bpy.data.materials.get("MI_UGR2_AKM_FireLance") or bpy.data.materials.new("MI_UGR2_AKM_FireLance")
    me.materials.append(ugr_mat); ugr_mi = len(me.materials) - 1
    uv_layers = list(bm.loops.layers.uv)
    pme = g_ob.data; pme.calc_loop_triangles()
    puv = pme.uv_layers[0].data
    pn  = [Vector(n.vector).normalized() for n in pme.corner_normals]
    vmap = {vi: bm.verts.new(pv.co) for vi, pv in enumerate(pme.vertices)}
    added = 0
    for poly in pme.polygons:
        try:
            nf = bm.faces.new([vmap[vi] for vi in poly.vertices])
            nf.material_index = ugr_mi; nf.smooth = True
            for lp, lidx in zip(nf.loops, poly.loop_indices):
                nv = pn[lidx]; lp[lnx], lp[lny], lp[lnz] = nv.x, nv.y, nv.z
                for uvl in uv_layers: lp[uvl].uv = puv[lidx].uv
            added += 1
        except ValueError:
            pass
    bpy.data.objects.remove(g_ob, do_unlink=True)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method="BEAUTY", ngon_method="BEAUTY")
    out_n = []
    for f in bm.faces:
        f.smooth = True
        for lp in f.loops:
            vv = Vector((lp[lnx], lp[lny], lp[lnz]))
            out_n.append(vv.normalized() if vv.length > 1e-5 else f.normal.normalized())
    bm.loops.layers.float.remove(lnx); bm.loops.layers.float.remove(lny); bm.loops.layers.float.remove(lnz)
    bm.to_mesh(me); bm.free(); me.update(); me.normals_split_custom_set(out_n)
    meta = export_ue_bin(ob, MESH_DIR / bin_name,
                         ["M_FL_R25_EmberBody", "M_FL_R25_CNCHardware", "M_UGR2_TriggerGuard"])
    print(f"  EXT   {Path(bin_name).stem:28s}: del={len(del_faces):4d} add={added:4d} mats=3", flush=True)
    return {
        "ue_path": ue_path, "bin": bin_name,
        "mat_name": "MI_UGR2_AKM_FireLance", "tex_info": tex_info, "mount": fl_spec["mount"], "meta": meta,
    }


def main():
    print("=== 1) BUILDING ALL 6 UNIVERSAL UGR-2 GRIPS ===", flush=True)
    grips_reg = build_all6_ugr2_grips()

    RIFLE_SPECS = [
        # --- M4A1 (3) ---
        {
            "key": "m4a1_factory", "guard_arch": "upgrade_bar_only", "force_rebake": False,
            "guard_style": "m4_milspec", "tex_key": "m4_milspec", "mat_name": "MI_UGR2_M4_MilSpec",
            "mount": compose_mount(0.00, +2.41, +2.100, sx=1.00, sy=0.94, sz=1.00),
            "delete_old_guard": {"y_min": 4.05, "y_max": 7.75, "z_max": -0.95, "x_abs_max": 0.65},
            "guard_y_front": 5.55, "bar_y0": 1.48, "bar_y1": 6.04, "pin_r_y": 1.56, "pin_f_y": 5.96, "pin_hw": 0.952,
            "tuck_rear_tang": {"y_from": -2.50, "y_target": -3.19, "z_max": 0.78},
            "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.40},
        },
        {
            "key": "m4a1_frost", "guard_arch": "ar_billet", "force_rebake": False,
            "guard_style": "m4_frost", "tex_key": "m4_frost", "mat_name": "MI_UGR2_M4_Frost",
            "mount": compose_mount(0.00, +2.41, +2.100, sx=1.00, sy=0.94, sz=1.00),
            "delete_old_guard": {"y_min": 2.15, "y_max": 7.65, "z_max": 1.95, "x_abs_max": 1.12},
            "guard_y_front": 5.88, "guard_z_top": 0.45, "seal_ceiling": True,
            "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.40},
        },
        {
            "key": "m4a1_energy", "guard_arch": "ar_billet", "force_rebake": False,
            "guard_style": "energy_billet", "tex_key": "energy_billet", "mat_name": "MI_UGR2_Energy_Billet",
            "mount": compose_mount(0.00, +2.41, +1.755, sx=0.96, sy=0.90, sz=1.00),
            "delete_old_guard": {"y_min": 1.45, "y_max": 8.70, "z_max": 1.72, "x_abs_max": 1.15},
            "protect_blade_box": (-0.43, +0.43, 3.80, 5.42, -1.38, 2.00),
            "guard_y_front": 7.04, "guard_z_top": 0.45, "seal_ceiling": True,
            "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.40},
        },
        # --- HK416 (3) --- Exact Mil-Spec `倒 L` ears at Y=+1.94, Z=+2.49.. -0.94 (H=3.43 cm, |X|=0.94 cm)!
        {
            "key": "hk416_factory", "guard_arch": "upgrade_bar_only", "force_rebake": False,
            "guard_style": "hk416_milspec", "tex_key": "hk416_milspec", "mat_name": "MI_UGR2_HK416_MilSpec",
            "mount": compose_mount(0.00, +1.94, +2.49, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 3.75, "y_max": 7.25, "z_max": -0.52, "x_abs_max": 0.68},
            "guard_y_front": 5.50, "bar_y0": 1.74, "bar_y1": 5.44, "pin_r_y": 1.84, "pin_f_y": 5.34, "pin_hw": 0.946,
            "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.60},
        },
        {
            "key": "hk416_silenthunter", "guard_arch": "upgrade_bar_only", "force_rebake": False,
            "guard_style": "hk416_silenthunter", "tex_key": "hk416_silenthunter", "mat_name": "MI_UGR2_HK416_SilentHunter",
            "mount": compose_mount(0.00, +1.94, +2.49, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 3.75, "y_max": 7.25, "z_max": -0.52, "x_abs_max": 0.68},
            "guard_y_front": 5.50, "bar_y0": 1.74, "bar_y1": 5.44, "pin_r_y": 1.84, "pin_f_y": 5.34, "pin_hw": 0.946,
            "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.60},
        },
        {
            "key": "hk416_hydraulic", "guard_arch": "upgrade_bar_only", "force_rebake": False,
            "guard_style": "hk416_hydraulic", "tex_key": "hk416_hydraulic", "mat_name": "MI_UGR2_HK416_Hydraulic",
            "mount": compose_mount(0.00, +1.94, +2.49, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 3.75, "y_max": 7.25, "z_max": -0.52, "x_abs_max": 0.68},
            "guard_y_front": 5.50, "bar_y0": 1.74, "bar_y1": 5.44, "pin_r_y": 1.84, "pin_f_y": 5.34, "pin_hw": 0.946,
            "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.60},
        },
        # --- M16A2 (3) --- Guard bottom aligned to magwell (-0.77 cm, H=2.42 cm) with full 1:1 unsquished grip!
        {
            "key": "m16a2_factory", "guard_arch": "ar_billet", "force_rebake": False,
            "guard_style": "m16_milspec", "tex_key": "m16_milspec", "mat_name": "MI_UGR2_M16_MilSpec",
            "mount": compose_mount(0.00, +2.98, +1.65, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 2.65, "y_max": 8.95, "z_max": 1.52, "x_abs_max": 1.18},
            "guard_y_front": 6.18, "guard_z_top": 0.45, "guard_z_bot": -2.42, "seal_ceiling": True,
            "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.20},
        },
        {
            "key": "m16a2_dawn", "guard_arch": "ar_billet", "force_rebake": False,
            "guard_style": "m16_dawn", "tex_key": "m16_dawn", "mat_name": "MI_UGR2_M16_DawnVerdict",
            "mount": compose_mount(0.00, +2.98, +1.63, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 2.65, "y_max": 8.95, "z_max": 1.50, "x_abs_max": 1.18},
            "guard_y_front": 6.18, "guard_z_top": 0.45, "guard_z_bot": -2.42, "seal_ceiling": True,
            "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.20},
        },
        {
            "key": "m16a2_astral", "guard_arch": "ar_billet", "force_rebake": False,
            "guard_style": "m16_astral", "tex_key": "m16_astral", "mat_name": "MI_UGR2_M16_AstralOrrery",
            "mount": compose_mount(0.00, +2.98, +1.63, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 2.65, "y_max": 8.95, "z_max": 1.50, "x_abs_max": 1.18},
            "guard_y_front": 6.18, "guard_z_top": 0.45, "guard_z_bot": -2.42, "seal_ceiling": True,
            "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.20},
        },
        # --- QBZ-191 (3) --- Exact full 34.3 mm UGR-2 at (+0.07, +1.62, +2.50)!
        {
            "key": "qbz191_factory", "guard_arch": "ar_billet", "force_rebake": False,
            "guard_style": "qbz_factory", "tex_key": "qbz_factory", "mat_name": "MI_UGR2_QBZ191_Factory",
            "mount": compose_mount(+0.07, +1.62, +2.50, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 1.35, "y_max": 7.20, "z_max": 2.05, "x_abs_max": 1.08},
            "protect_blade_box": (-0.48, +0.48, 3.05, 5.02, -0.35, 2.55),
            "guard_y_front": 5.76, "guard_z_top": 0.45, "seal_ceiling": True,
            "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.50},
        },
        {
            "key": "qbz191_obsidian", "guard_arch": "ar_billet", "force_rebake": False,
            "guard_style": "qbz_obsidian", "tex_key": "qbz_obsidian", "mat_name": "MI_UGR2_QBZ191_Obsidian",
            "mount": compose_mount(+0.07, +1.62, +2.50, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 0.90, "y_max": 7.20, "z_max": 2.05, "x_abs_max": 1.05},
            "guard_y_front": 5.76, "guard_z_top": 0.45, "seal_ceiling": True,
            "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.50},
        },
        {
            "key": "qbz191_argent", "guard_arch": "ar_billet", "force_rebake": False,
            "guard_style": "qbz_argent", "tex_key": "qbz_argent", "mat_name": "MI_UGR2_QBZ191_Argent",
            "mount": compose_mount(+0.07, +1.62, +2.50, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": 0.65, "y_max": 7.25, "z_max": 2.15, "x_abs_max": 1.05},
            "guard_y_front": 5.76, "guard_z_top": 0.45, "seal_ceiling": True,
            "converge_stock_grip": {"mode": "full_d", "z_top_max": 0.008, "z_blend_bot": -4.50},
        },
        # --- AKM (3) --- Factory + AEGIS share proven forged guard; FireLance guard upgraded on Exterior!
        {
            "key": "akm_factory", "guard_arch": "akm_swept", "add_flange_rivets": True, "force_rebake": False,
            "guard_style": "akm_forged", "tex_key": "akm_forged", "mat_name": "MI_UGR2_AKM_ForgedSteel",
            "mount": compose_mount(+0.08, -0.35, +1.42, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": -0.55, "y_max": 5.25, "z_max": 1.38, "x_abs_max": 1.18},
            "guard_y_front": 5.55, "guard_z_top": 0.42, "seal_ceiling": False,
            "converge_stock_grip": {"mode": "akm_wood", "z_top_max": 0.010, "z_lift_top": 0.04},
        },
        {
            "key": "akm_aegis", "guard_arch": "akm_swept", "add_flange_rivets": True, "force_rebake": False,
            "guard_style": "akm_forged", "tex_key": "akm_forged", "mat_name": "MI_UGR2_AKM_ForgedSteel",
            "mount": compose_mount(+0.08, -0.35, +1.42, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": -0.55, "y_max": 5.25, "z_max": 1.38, "x_abs_max": 1.18},
            "guard_y_front": 5.55, "guard_z_top": 0.42, "seal_ceiling": False,
            "converge_stock_grip": {"mode": "akm_wood", "z_top_max": 0.010, "z_lift_top": 0.14},
        },
        {
            "key": "akm_firelance", "keep_original_guard": True,
            "mount": compose_mount(+0.08, -0.35, +0.84, sx=1.00, sy=1.00, sz=1.00),
            "converge_stock_grip": {"mode": "akm_wood", "z_top_max": 0.010, "z_lift_top": 0.16},
        },
        # --- A762 (3) --- Factory gets forged swept guard + rivets; EMRail & Amethyst get 5-axis CNC billet!
        {
            "key": "a762_factory", "guard_arch": "akm_swept", "add_flange_rivets": True, "force_rebake": False,
            "guard_style": "a762_forged", "tex_key": "a762_forged", "mat_name": "MI_UGR2_A762_Forged",
            "mount": compose_mount(+0.06, -0.88, +1.88, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": -2.95, "y_max": 5.10, "z_max": 1.48, "x_abs_max": 0.92},
            "guard_y_front": 6.08, "guard_z_top": 0.48, "seal_ceiling": True,
            "converge_stock_grip": {"mode": "a762_sleek", "z_top_max": 0.040},
        },
        {
            "key": "a762_emrail", "guard_arch": "ar_billet", "force_rebake": False,
            "guard_style": "a762_emrail", "tex_key": "a762_emrail", "mat_name": "MI_UGR2_A762_EMRail",
            "mount": compose_mount(+0.06, -0.88, +1.88, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": -2.95, "y_max": 5.10, "z_max": 1.48, "x_abs_max": 0.92},
            "guard_y_front": 6.08, "guard_z_top": 0.48, "seal_ceiling": True,
            "converge_stock_grip": {"mode": "a762_sleek", "z_top_max": 0.040},
        },
        {
            "key": "a762_amethyst", "guard_arch": "ar_billet", "force_rebake": False,
            "guard_style": "a762_amethyst", "tex_key": "a762_amethyst", "mat_name": "MI_UGR2_A762_Amethyst",
            "mount": compose_mount(+0.06, -0.88, +1.88, sx=1.00, sy=1.00, sz=1.00),
            "delete_old_guard": {"y_min": -2.95, "y_max": 5.10, "z_max": 1.48, "x_abs_max": 0.92},
            "guard_y_front": 6.08, "guard_z_top": 0.48, "seal_ceiling": True,
            "converge_stock_grip": {"mode": "a762_sleek", "z_top_max": 0.040},
        },
    ]

    import os
    only_env = os.environ.get("UGR2_ONLY_KEYS", "").strip()
    only_set = {k.strip() for k in only_env.split(",") if k.strip()} if only_env else None
    prev_reg_path = WORK_DIR / "ugr2_rifles_registry.json"
    prev_reg = json.loads(prev_reg_path.read_text(encoding="utf-8")) if (only_set and prev_reg_path.exists()) else None
    prev_by_key = {r["key"]: r for r in prev_reg["rifles"]} if prev_reg else {}

    print("\n=== 2) PROCESSING RIFLE SKELETAL MESHES + 2K CYCLES PBR BAKES ===", flush=True)
    rifle_rows = []
    for sp in RIFLE_SPECS:
        if only_set and sp["key"] not in only_set and sp["key"] in prev_by_key:
            rifle_rows.append(prev_by_key[sp["key"]])
        else:
            rifle_rows.append(modify_rifle_skeletal_mesh(sp))

    print("\n=== 3) PRESERVING PREVIOUSLY MERGED FIRELANCE EXTERIORS ===", flush=True)
    if prev_reg is None and prev_reg_path.exists():
        prev_reg = json.loads(prev_reg_path.read_text(encoding="utf-8"))
    if prev_reg and "firelance_exterior" in prev_reg and "firelance_opticclear" in prev_reg:
        fl_ext_row = prev_reg["firelance_exterior"]
        fl_opt_row = prev_reg["firelance_opticclear"]
    else:
        fl_ext_row = modify_firelance_exterior(
            MAN["exteriors"]["akm_firelance_ext"]["fbx_path"],
            MAN["exteriors"]["akm_firelance_ext"]["ue_path"],
            "SM_AKM_RedRidge_Exterior_UGR2.bin", force_rebake=False,
        )
        fl_opt_row = modify_firelance_exterior(
            str(WORK_DIR / "ExportedExteriorsFBX" / "akm_firelance_opticclear.fbx"),
            "/Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_OpticClear",
            "SM_AKM_RedRidge_OpticClear_UGR2.bin", force_rebake=False,
        )

    reg = {
        "standard": "UGR-2_Production_Rifles_18Bodies_6Grips",
        "grips": grips_reg,
        "rifles": rifle_rows,
        "firelance_exterior": fl_ext_row,
        "firelance_opticclear": fl_opt_row,
    }
    prev_reg_path.write_text(json.dumps(reg, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSTEP2_ALL18_RIFLES_BUILD_DONE ({time.time()-t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
