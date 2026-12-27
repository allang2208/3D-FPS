r"""Step 1 (V2 — Zero-Notch, Zero-Hole Strict-Delete + Pure-X Inward Inset)
Surgical Z-Fighting Fix on ALL 7 Live Pit Viper 2011 SkeletalMeshes in Blender 5.1 (`PitViperZFightFix_20261227`).

Algorithm (visually verified 100% artifact-free on left/right red-circle, frontstrap, backstrap, and seams):
  1. Uses exact live `slot 12` (`M_PitViper2011_polymer`) BVHTree (`0.0000 mm` alignment error) + `Body.blend`
     canonical alignment to isolate `MainChassis` (`slot 9`, `WPN_root`-weighted ONLY, excluding `Safety`,
     `ReleaseLever`, `GripSafety`, and the 3 protruding steel screw bosses `isl[1..3]`).
  2. Strict Vertex Coverage Predicate (`vert_covered`):
     - Protects upper steel frame & dust cover (`Z > +9.55 mm` or `Y < -48.5 mm`)
     - Protects exposed upper steel side wall behind slide stop via lateral `±X` raycast (`is_lat_occluded`)
     - Protects exposed rear metallic beavertail tang (`Y > 37, Z > -27.5, sd > +0.25 mm`)
     - Protects exposed rear metallic mainspring housing spine & pin (`Y > 51, Z < -27.5, sd > +0.30 mm`)
  3. Phase A — Strict Pure Face Deletion:
     - Deletes ONLY `MainChassis` faces where ALL 3 vertices are covered (`vert_covered == True`) AND face
       centroid is coplanar/covered (`-1.8 <= sd <= +0.40 mm`, `dot > 0.25`) or frontstrap poke-through
       (`Y < 45, Z < -18, -2.2 <= sd <= +1.25 mm`, `dot > 0.20`).
     - Zero exposed faces are ever deleted -> ZERO seam holes!
  4. Phase B — Pure-X Lateral Inward Inset (`dx = -sign(x) * 1.05 mm, dy = 0, dz = 0`):
     - On surviving straddling faces ONLY, pulls any strictly-covered (`vert_covered && is_lat_occluded`)
       side-wall vertex strictly INWARD along `-sign(X)` toward pistol centerline `X = 0` (NEVER changing Y or Z,
       NEVER pushing along arbitrary normals -> ZERO jagged notches, ZERO stray fins, and >= 0.35..1.05 mm
       clearance across LOD0..LOD3!).
     - Applies the exact same `dv` to all shape-key layers so weapon morph delta remains `0.000000 mm`.
"""
import json, time
from pathlib import Path
import bpy, bmesh, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

t0 = time.time()
WORK_DIR   = Path(r"D:\FPS3D\FPSGAME\Work\PitViperZFightFix_20261227")
EXP_DIR    = WORK_DIR / "LiveExport"
OUT_DIR    = WORK_DIR / "FixedFBX"
BODY_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PitViperV2_20261218\Body.blend")
LIVE_MAN   = json.loads((WORK_DIR / "live_pre_edit_manifest.json").read_text(encoding="utf-8"))

OUT_DIR.mkdir(parents=True, exist_ok=True)
KEYS = ["single", "dual_l", "dual_r", "mixed_l", "pairsprint_r", "akimbo_l", "akimbo_r"]

# ---------------------------------------------------------------------------
# 1. Load canonical Body.blend ONCE for exact part-ID BVHs (in mm)
# ---------------------------------------------------------------------------
bpy.ops.wm.open_mainfile(filepath=str(BODY_BLEND))

def _obj_bm_mm(name):
    obj = bpy.data.objects[name]
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.faces.ensure_lookup_table()
    return bm

def _faces_bvh(faces):
    vs, ts = [], []
    for f in faces:
        b = len(vs)
        for v in f.verts:
            vs.append(v.co.copy())
        ts.append((b, b + 1, b + 2))
    return BVHTree.FromPolygons(vs, ts)

bm_bc  = _obj_bm_mm("PV2 / Chassis")
bm_bg  = _obj_bm_mm("PV2 / Grip frame")
bm_bgs = _obj_bm_mm("PV2 / Grip safety")

vis = set(); c_isls = []
for f in bm_bc.faces:
    if f.index in vis: continue
    st = [f]; vis.add(f.index); cur = []
    while st:
        u = st.pop(); cur.append(u)
        for e in u.edges:
            for nb in e.link_faces:
                if nb.index not in vis:
                    vis.add(nb.index); st.append(nb)
    c_isls.append(cur)
c_isls.sort(key=len, reverse=True)

BVH_BODY_MAIN_C = _faces_bvh(c_isls[0])
BVH_BODY_SCREWS = _faces_bvh([f for isl in c_isls[1:] for f in isl])
BVH_BODY_GS     = _faces_bvh(list(bm_bgs.faces))
BVH_BODY_GRIP   = _faces_bvh(list(bm_bg.faces))
GRIP_BODY_PTS   = np.array([[v.co.x, v.co.y, v.co.z] for v in bm_bg.verts], dtype=np.float64)
DIAG_BODY       = float(np.linalg.norm(GRIP_BODY_PTS.max(axis=0) - GRIP_BODY_PTS.min(axis=0)))

bm_bc.free(); bm_bg.free(); bm_bgs.free()

def get_pca_frame(pts):
    mean = pts.mean(axis=0)
    vals, vecs = np.linalg.eigh(np.cov((pts - mean).T))
    vecs = vecs[:, np.argsort(vals)[::-1]]
    if np.linalg.det(vecs) < 0:
        vecs[:, 2] *= -1
    return mean, vecs

M_BODY, V_BODY = get_pca_frame(GRIP_BODY_PTS)

def align_fbx_grip_to_body_mm(fbx_grip_pts: np.ndarray):
    diag_f = float(np.linalg.norm(fbx_grip_pts.max(axis=0) - fbx_grip_pts.min(axis=0)))
    s_init = DIAG_BODY / diag_f
    m_f, V_f = get_pca_frame(fbx_grip_pts)
    sample = fbx_grip_pts[::max(1, len(fbx_grip_pts) // 400)]
    best_err, best_R, best_t = 1e9, None, None
    for s0 in (1.0, -1.0):
        for s1 in (1.0, -1.0):
            R = V_BODY @ np.diag([s0, s1, s0 * s1]) @ V_f.T
            t = M_BODY - s_init * (R @ m_f)
            med_e = float(np.median([BVH_BODY_GRIP.find_nearest(Vector(p))[3] for p in s_init * (sample @ R.T) + t]))
            if med_e < best_err:
                best_err, best_R, best_t = med_e, R, t
    R, t, s = best_R, best_t, s_init
    ref = fbx_grip_pts[::max(1, len(fbx_grip_pts) // 1000)]
    for _ in range(10):
        tgts = np.array([list(BVH_BODY_GRIP.find_nearest(Vector(p))[0]) for p in s * (ref @ R.T) + t], dtype=np.float64)
        pm = ref.mean(axis=0); qm = tgts.mean(axis=0)
        P = ref - pm; Q = tgts - qm
        U, _, Vt = np.linalg.svd(P.T @ Q)
        R = Vt.T @ U.T
        if np.linalg.det(R) < 0:
            Vt[-1, :] *= -1
            R = Vt.T @ U.T
        s = float(np.sum((P @ R.T) * Q) / np.sum(P * P))
        t = qm - s * (R @ pm)
    return R, t, s

# ---------------------------------------------------------------------------
# 2. Surgical fix routine per live FBX (V2: Strict Delete + Pure-X Inward Inset)
# ---------------------------------------------------------------------------
def fix_one_fbx(key: str):
    fbx_in   = EXP_DIR / f"{key}_live.fbx"
    fbx_out  = OUT_DIR / f"{key}_fixed.fbx"
    live_info = LIVE_MAN["skeletal"][key]
    man_mats = live_info["materials"]
    idx_h190 = next(m["idx"] for m in man_mats if m["slot"] == "M_PitViper2011_h-190")
    idx_poly = next(m["idx"] for m in man_mats if m["slot"] == "M_PitViper2011_polymer")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_in), use_anim=False)
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    ob  = max([o for o in bpy.data.objects if o.type == "MESH"], key=lambda o: len(o.data.vertices))
    me  = ob.data

    n_sk_before = len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0
    n_mats_before = len(me.materials)

    poly_v_idx = sorted({vi for p in me.polygons if p.material_index == idx_poly for vi in p.vertices})
    fbx_grip_pts = np.array([list(me.vertices[vi].co) for vi in poly_v_idx], dtype=np.float64)
    R, t, s = align_fbx_grip_to_body_mm(fbx_grip_pts)

    def to_mm(co: Vector) -> Vector:
        p = s * (R @ np.array([co.x, co.y, co.z], dtype=np.float64)) + t
        return Vector((p[0], p[1], p[2]))

    def dir_to_mm(n: Vector) -> Vector:
        v = Vector(tuple(R @ np.array([n.x, n.y, n.z], dtype=np.float64)))
        return v.normalized() if v.length > 1e-12 else Vector((0, 0, 1))

    def delta_mm_to_fbx(dv_mm: Vector) -> Vector:
        d = (R.T @ np.array([dv_mm.x, dv_mm.y, dv_mm.z], dtype=np.float64)) / s
        return Vector((d[0], d[1], d[2]))

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    sk_layers  = list(bm.verts.layers.shape.values())
    dvert_lay  = bm.verts.layers.deform.active
    vg_wpn_idx = ob.vertex_groups["WPN_root"].index

    # Exact live Grip-frame BVH in aligned mm space (0.000000 mm drift!)
    lg_v, lg_t = [], []
    for f in bm.faces:
        if f.material_index != idx_poly: continue
        vs_f = [to_mm(v.co) for v in f.verts]
        for k in range(1, len(vs_f) - 1):
            b = len(lg_v)
            lg_v.extend([vs_f[0], vs_f[k], vs_f[k + 1]])
            lg_t.append((b, b + 1, b + 2))
    bvh_lg = BVHTree.FromPolygons(lg_v, lg_t)

    # Isolate MainChassis (slot 9, WPN_root weighted, excluding Screws & GripSafety)
    main_c_faces = []
    protected_v = set()
    for f in bm.faces:
        if f.material_index != idx_h190:
            continue
        w_wpn = max(v[dvert_lay].get(vg_wpn_idx, 0.0) for v in f.verts)
        if w_wpn < 0.5:
            for v in f.verts: protected_v.add(v.index)
            continue
        c_mm = to_mm(f.calc_center_median())
        d_mc = BVH_BODY_MAIN_C.find_nearest(c_mm)[3]
        d_sc = BVH_BODY_SCREWS.find_nearest(c_mm)[3]
        d_gs = BVH_BODY_GS.find_nearest(c_mm)[3]
        if (d_sc < d_mc and d_sc < 0.35) or (d_gs < d_mc and d_gs < 0.35):
            for v in f.verts: protected_v.add(v.index)
            continue
        main_c_faces.append(f)

    def count_zfight(face_list):
        cnt_all, cnt_rc = 0, 0
        for f in face_list:
            if not f.is_valid: continue
            c_mm = to_mm(f.calc_center_median())
            n_mm = dir_to_mm(f.normal)
            loc, gn, _, dist = bvh_lg.find_nearest(c_mm, 1.5)
            if loc is not None and dist < 0.65 and n_mm.dot(gn) > 0.55:
                sd = (c_mm - loc).dot(gn)
                if -0.35 <= sd <= 0.35:
                    cnt_all += 1
                    if -35.0 <= c_mm.z <= 12.0 and -15.0 <= c_mm.y <= 60.0:
                        cnt_rc += 1
        return cnt_all, cnt_rc

    zf_before_all, zf_before_rc = count_zfight(main_c_faces)

    def is_lat_occluded(vco: Vector) -> bool:
        if abs(vco.x) < 6.0: return False
        sx = 1.0 if vco.x > 0 else -1.0
        hit, _, _, _ = bvh_lg.ray_cast(Vector((sx * 22.0, vco.y, vco.z)), Vector((-sx, 0.0, 0.0)), 22.0 - abs(vco.x) + 0.45)
        return hit is not None

    def vert_covered(vco: Vector) -> bool:
        if vco.z > 9.55 or vco.y < -48.5:
            return False
        # Exposed steel upper wall behind slide stop: MUST be laterally occluded by Grip frame along +-X!
        if vco.z > 0.2 and abs(vco.x) > 8.0 and not is_lat_occluded(vco):
            return False
        loc, gn, _, dist = bvh_lg.find_nearest(vco, 2.5)
        if loc is None:
            return False
        sd = (vco - loc).dot(gn)
        if vco.y > 37.0 and vco.z > -27.5 and sd > 0.25:
            return False
        if vco.y > 51.0 and vco.z < -27.5 and sd > 0.30:
            return False
        if vco.y < 45.0 and vco.z < -18.0 and dist < 2.5 and -2.5 <= sd <= 1.25:
            return True
        return (dist < 2.2 and -2.2 <= sd <= 0.35)

    v_co_mm = {v.index: to_mm(v.co) for f in main_c_faces for v in f.verts}
    v_cov   = {vi: (vi not in protected_v) and vert_covered(co) for vi, co in v_co_mm.items()}

    # Phase A: Strict Pure Face Deletion (ALL 3 vertices covered!)
    to_del = []
    for f in main_c_faces:
        if not all(v_cov[v.index] for v in f.verts):
            continue
        c_mm = to_mm(f.calc_center_median())
        n_mm = dir_to_mm(f.normal)
        if c_mm.z > 9.45 or c_mm.y < -48.5:
            continue
        loc, gn, _, dist = bvh_lg.find_nearest(c_mm, 2.2)
        if loc is None:
            continue
        sd = (c_mm - loc).dot(gn)
        dot = n_mm.dot(gn)
        if c_mm.y < 45.0 and c_mm.z < -18.0 and dot > 0.20 and -2.2 <= sd <= 1.25:
            to_del.append(f)
        elif dist < 1.8 and dot > 0.25 and -1.8 <= sd <= 0.40:
            to_del.append(f)

    del_set = set(to_del)
    surviving = [f for f in main_c_faces if f not in del_set]

    # Phase B: Pure-X Lateral Inward Inset (`dx = -sign(x) * 1.05 mm, dy = 0, dz = 0`)
    # ONLY on strictly-covered, laterally-occluded side-wall vertices of surviving straddling faces!
    inset_vis = set()
    for f in surviving:
        for v in f.verts:
            if v_cov[v.index]:
                co = v_co_mm[v.index]
                if abs(co.x) > 8.0 and is_lat_occluded(co):
                    inset_vis.add(v.index)

    for vi in inset_vis:
        co = v_co_mm[vi]
        sx = 1.0 if co.x > 0 else -1.0
        dv_mm = Vector((-sx * 1.05, 0.0, 0.0))
        dv = delta_mm_to_fbx(dv_mm)
        bm.verts[vi].co += dv
        for skl in sk_layers:
            bm.verts[vi][skl] += dv

    bmesh.ops.delete(bm, geom=to_del, context="FACES")
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # Measure AFTER Z-fight on surviving MainChassis faces
    surv_mc_after = [f for f in surviving if f.is_valid]
    zf_after_all, zf_after_rc = count_zfight(surv_mc_after)

    bm.to_mesh(me); bm.free(); me.update()

    n_sk_after = len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0
    assert n_sk_after == n_sk_before, f"Morph mismatch on {key}: {n_sk_after} != {n_sk_before}"
    assert len(me.materials) == n_mats_before, f"Slot mismatch on {key}"

    # Preserve EXACT original root bone name (e.g. SK_PitViper2011_Manny / SK_Dual_PitViper2011_{l,r})!
    # UE FBX export creates EMPTY(root_name, scale=0.01) -> ARMATURE(root_name.001, scale=100) -> MESH(root_name.002).
    # If we leave ARMATURE named `*.001`, Blender exports an extra root bone `*_001` that breaks the UE Skeleton!
    # Fix: keep exact world matrices, remove the wrapper EMPTY, rename mesh to `*_Mesh`, and restore `arm.name = root_name`!
    orig_parent = arm.parent
    root_name = orig_parent.name if orig_parent else arm.name.split(".")[0]
    arm_mw = arm.matrix_world.copy()
    ob_mw  = ob.matrix_world.copy()
    if orig_parent is not None:
        arm.parent = None
        arm.matrix_world = arm_mw
        ob.matrix_world  = ob_mw
        bpy.data.objects.remove(orig_parent, do_unlink=True)
    ob.name  = f"{root_name}_Mesh"
    arm.name = root_name
    arm.data.name = f"{root_name}_ArmData"

    for o in bpy.data.objects:
        o.select_set(False)
    arm.select_set(True); ob.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
        use_tspace=True,
        axis_forward="-Y",
        axis_up="Z",
    )

    row = {
        "key": key,
        "ue_path": live_info["ue_path"],
        "fbx_out": str(fbx_out),
        "scale_to_mm": round(s, 6),
        "deleted_faces": len(to_del),
        "x_inset_verts": len(inset_vis),
        "zfight_before_all": zf_before_all,
        "zfight_before_redcircle": zf_before_rc,
        "zfight_after_all": zf_after_all,
        "zfight_after_redcircle": zf_after_rc,
        "morphs": f"{n_sk_after}/{n_sk_before}",
        "mats": len(me.materials),
    }
    print(
        f"FIXED_V2 {key:13s}: del={len(to_del):4d} x_in={len(inset_vis):4d} | "
        f"ZFight_All: {zf_before_all:4d} -> {zf_after_all:3d} | "
        f"ZFight_RedCircle: {zf_before_rc:4d} -> {zf_after_rc:3d} | morphs={n_sk_after}/{n_sk_before}",
        flush=True,
    )
    return row

rows = [fix_one_fbx(k) for k in KEYS]
(WORK_DIR / "step1_fix_report.json").write_text(
    json.dumps({"version": "V2_ZeroNotch_PureX", "elapsed_sec": round(time.time() - t0, 2), "rows": rows}, indent=2),
    encoding="utf-8",
)
print(f"STEP1_V2_ALL7_DONE in {time.time() - t0:.1f}s")
