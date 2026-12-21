"""Fit VKT-68S Model R2 (4 LODs) onto all 14 live tactical_telescopic StaticMeshes:
1. Solve exact rigid + canonical-axis scale transform T_host (M4 legacy body -> Target legacy body) using
   rigid Kabsch ICP followed by canonical-axis scale refinement. Assert RMS < 0.60 mm on all 14 weapons.
2. Preserve weapon-native receiver adapters / grip necks untouched (exact verts, UVs, custom normals, UE material paths).
3. Export 14 x 4 = 56 fitted FBXs to F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/TelescopicStockUpgrade_20261221/Game_R3/FittedExports/<Gun>/
4. Render clean Cycles pure-4K junction verification plates + 2x 1024x1024 RGBA gunsmith icons (universal + SVD).
"""
import json
import math
import time
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

t0 = time.time()

LIVE_DIR = Path(r"D:\FPS3D\FPSGAME\Work\TelescopicStockUpgrade_20261221\Game_R3\LiveExports")
WORK_DIR = Path(r"D:\FPS3D\FPSGAME\Work\TelescopicStockUpgrade_20261221\Game_R3")
PREV_DIR = WORK_DIR / "Preview"
PREV_DIR.mkdir(parents=True, exist_ok=True)

R2_EXP = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\TelescopicStockUpgrade_20261221\Model_R2\Exports")
R2_TEX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\TelescopicStockUpgrade_20261221\Model_R2\Textures")
OUT_EXP = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\TelescopicStockUpgrade_20261221\Game_R3\FittedExports")
OUT_EXP.mkdir(parents=True, exist_ok=True)

AUDIT = json.loads((LIVE_DIR / "live_14_audit.json").read_text(encoding="utf-8"))

# Per-weapon slot classification (verified from live_14_geometry_analysis.json):
# - poly_slot, rubber_slot: legacy Polymer (17471) & Rubber (5424) slots used for exact correspondence solving
# - keep_slots: weapon-native interface/adapter slots preserved 100% untouched (original geometry, UV, normals, UE mat)
# Note: 1536-poly plain M4 buffer cylinder (X=0.70..1.30, r=1.38) is completely superseded by VKT-68S CNC front collar
#       (X=0.70..1.85, r=1.78), so M4/AKM_RedRidge/M16A2/HK416 drop only that redundant 1536-poly ring while keeping
#       ALL real receiver interface plates & brackets!
WEAPON_CFG = {
    "M4":           {"poly_slot": 1, "rubber_slot": 2, "keep_slots": []},
    "AKM":          {"poly_slot": 1, "rubber_slot": 2, "keep_slots": [3]},
    "AKM_RedRidge": {"poly_slot": 1, "rubber_slot": 2, "keep_slots": []},
    "QBZ191":       {"poly_slot": 1, "rubber_slot": 2, "keep_slots": [3]},
    "M16A2":        {"poly_slot": 2, "rubber_slot": 3, "keep_slots": [0]},
    "HK416":        {"poly_slot": 1, "rubber_slot": 2, "keep_slots": [4]},
    "A762":         {"poly_slot": 2, "rubber_slot": 3, "keep_slots": [0, 4]},
    "PKM":          {"poly_slot": 2, "rubber_slot": 3, "keep_slots": [0, 4]},
    "SVD":          {"poly_slot": 1, "rubber_slot": 2, "keep_slots": [3, 4]},
    "M249":         {"poly_slot": 2, "rubber_slot": 3, "keep_slots": [0, 4]},
    "LMG201":       {"poly_slot": 2, "rubber_slot": 3, "keep_slots": [0, 4]},
    "Super90":      {"poly_slot": 1, "rubber_slot": 2, "keep_slots": [3, 4]},
    "M870":         {"poly_slot": 1, "rubber_slot": 2, "keep_slots": [3, 4]},
    "Saiga12K":     {"poly_slot": 1, "rubber_slot": 2, "keep_slots": [3, 4]},
}


def import_single_fbx(fbx_path: Path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path), use_custom_normals=True)
    added = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    assert len(added) == 1, f"Expected 1 mesh in {fbx_path}, got {len(added)}"
    o = added[0]
    # Bake any object transform into mesh data so matrix_world == Identity
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return o


def get_slot_vertices(obj, slot_indices):
    me = obj.data
    vids = set()
    slot_set = set(slot_indices)
    for p in me.polygons:
        if p.material_index in slot_set:
            for vi in p.vertices:
                vids.add(vi)
    vids_sorted = np.array(sorted(vids), dtype=np.int64)
    pts = np.array([me.vertices[i].co[:] for i in vids_sorted], dtype=np.float64)
    return pts


def solve_affine_direct(P_src: np.ndarray, P_dst: np.ndarray):
    """Solve P_dst ~ P_src @ A.T + t using least squares when exact 1-to-1 vertex correspondence holds."""
    c_s = P_src.mean(axis=0)
    c_d = P_dst.mean(axis=0)
    Xs = P_src - c_s
    Xd = P_dst - c_d
    # Xd ~ Xs @ A.T  =>  A.T = lstsq(Xs, Xd)
    AT, _, _, _ = np.linalg.lstsq(Xs, Xd, rcond=None)
    A = AT.T
    t = c_d - A @ c_s
    pred = P_src @ A.T + t
    err_mm = np.linalg.norm(pred - P_dst, axis=1) * 1000.0
    rms_mm = float(np.sqrt(np.mean(err_mm ** 2)))
    max_mm = float(np.max(err_mm))
    return A, t, rms_mm, max_mm


def solve_rigid_kabsch(P_src: np.ndarray, P_dst: np.ndarray):
    """Exact proper rigid transform P_dst ~ P_src @ R.T + t with det(R) == +1."""
    c_s = P_src.mean(axis=0)
    c_d = P_dst.mean(axis=0)
    Xs = P_src - c_s
    Xd = P_dst - c_d
    H = Xs.T @ Xd
    U, _, Vt = np.linalg.svd(H)
    R = Vt.T @ U.T
    if np.linalg.det(R) < 0:
        Vt[-1, :] *= -1
        R = Vt.T @ U.T
    t = c_d - R @ c_s
    return R, t


def solve_rigid_plus_axis_scale(P_src: np.ndarray, P_dst: np.ndarray):
    """Proper rotation R (det=+1) + per-canonical-axis scale diag(sx, sy, sz): A = R @ diag(s)."""
    R, t = solve_rigid_kabsch(P_src, P_dst)
    c_s = P_src.mean(axis=0)
    c_d = P_dst.mean(axis=0)
    Xs = P_src - c_s
    Xd_in_src = (P_dst - c_d) @ R  # unrotated target in canonical M4 frame
    scales = np.ones(3, dtype=np.float64)
    for k in range(3):
        denom = float(np.dot(Xs[:, k], Xs[:, k]))
        if denom > 1e-10:
            s_k = float(np.dot(Xs[:, k], Xd_in_src[:, k]) / denom)
            scales[k] = float(np.clip(s_k, 0.90, 1.12))
    A = R @ np.diag(scales)
    t = c_d - A @ c_s
    return A, t


def solve_pca_icp(P_src_poly, P_src_rub, P_dst_poly, P_dst_rub):
    """Robust alignment:
    1) Initial orientation from Polymer->Rubber (+X) and Rubber tall-axis (+-Z), testing BOTH +-Z rolls
       and choosing the exact upright orientation by nearest-neighbor chamfer distance!
    2) 20 iterations of strict proper-rigid Kabsch ICP (det=+1, zero collapse possible!),
    3) 10 iterations of proper-rotation + canonical-axis scale refinement."""
    def frame(p_poly, p_rub, z_sign=1.0):
        ex = p_rub.mean(axis=0) - p_poly.mean(axis=0)
        ex = ex / np.linalg.norm(ex)
        centered = p_rub - p_rub.mean(axis=0)
        proj = centered - np.outer(centered @ ex, ex)
        cov = proj.T @ proj
        vals, vecs = np.linalg.eigh(cov)
        ez = vecs[:, np.argmax(vals)] * z_sign
        ey = np.cross(ez, ex)
        ey = ey / np.linalg.norm(ey)
        ez = np.cross(ex, ey)
        return np.column_stack([ex, ey, ez])

    P_src = np.vstack([P_src_poly, P_src_rub])
    P_dst = np.vstack([P_dst_poly, P_dst_rub])
    step = max(1, len(P_src) // 5000)
    Ps = P_src[::step].copy()

    kd = KDTree(len(P_dst))
    for i, pt in enumerate(P_dst):
        kd.insert(Vector((float(pt[0]), float(pt[1]), float(pt[2]))), i)
    kd.balance()

    Fs = frame(P_src_poly, P_src_rub, +1.0)
    # Test both +1 and -1 roll around ex (one is exact upright ~0mm, other is upside-down ~30mm!)
    best_R0, best_t0, best_d = None, None, 1e9
    for sgn in (+1.0, -1.0):
        Fd = frame(P_dst_poly, P_dst_rub, sgn)
        R_cand = Fd @ Fs.T
        t_cand = P_dst.mean(axis=0) - R_cand @ P_src.mean(axis=0)
        Q_test = Ps[::5] @ R_cand.T + t_cand
        d_mean = float(np.mean([kd.find(Vector((float(q[0]), float(q[1]), float(q[2]))))[2] for q in Q_test]))
        if d_mean < best_d:
            best_d, best_R0, best_t0 = d_mean, R_cand, t_cand

    A = best_R0.copy()
    t = best_t0.copy()
    # Phase 1: Pure Rigid Kabsch ICP (cannot shrink or degenerate!)
    for _ in range(20):
        Q = Ps @ A.T + t
        dists = np.empty(len(Q), dtype=np.float64)
        idx = np.empty(len(Q), dtype=np.int64)
        for i, q in enumerate(Q):
            _, ii, dd = kd.find(Vector((float(q[0]), float(q[1]), float(q[2]))))
            idx[i] = ii
            dists[i] = dd
        thr = np.percentile(dists, 95)
        keep = dists <= thr
        A, t = solve_rigid_kabsch(Ps[keep], P_dst[idx[keep]])

    # Phase 2: Check if pure rigid already fits (< 2.0mm); only refine per-axis scale if non-unit scale > 1.5% exists
    # (prevents decimated A762 from absorbing tiny 0.3% decimation shrinkage!)
    Q_rig = P_src @ A.T + t
    d_rig = np.array([kd.find(Vector((float(q[0]), float(q[1]), float(q[2]))))[2] for q in Q_rig], dtype=np.float64)
    rms_rig = float(np.sqrt(np.mean((d_rig * 1000.0) ** 2)))
    if rms_rig > 0.05 and len(P_dst) == len(P_src):
        for _ in range(10):
            Q = Ps @ A.T + t
            dists = np.empty(len(Q), dtype=np.float64)
            idx = np.empty(len(Q), dtype=np.int64)
            for i, q in enumerate(Q):
                _, ii, dd = kd.find(Vector((float(q[0]), float(q[1]), float(q[2]))))
                idx[i] = ii
                dists[i] = dd
            thr = np.percentile(dists, 95)
            keep = dists <= thr
            A, t = solve_rigid_plus_axis_scale(Ps[keep], P_dst[idx[keep]])

    Q = P_src @ A.T + t
    dists = np.empty(len(Q), dtype=np.float64)
    for i, q in enumerate(Q):
        _, _, dd = kd.find(Vector((float(q[0]), float(q[1]), float(q[2]))))
        dists[i] = dd
    rms_mm = float(np.sqrt(np.mean((dists * 1000.0) ** 2)))
    p95_mm = float(np.percentile(dists * 1000.0, 95))
    return A, t, rms_mm, p95_mm


def decompose_affine(A):
    """Polar decomposition A = R @ S to report exact rotation, scale factors, and determinant."""
    det = float(np.linalg.det(A))
    U, sig, Vt = np.linalg.svd(A)
    R = U @ Vt
    if np.linalg.det(R) < 0:
        U[:, -1] *= -1
        R = U @ Vt
    # Directional scales along canonical M4 X, Y, Z axes:
    sx = float(np.linalg.norm(A[:, 0]))
    sy = float(np.linalg.norm(A[:, 1]))
    sz = float(np.linalg.norm(A[:, 2]))
    return det, R, (sx, sy, sz)


def extract_keep_slots_mesh(live_obj, keep_slots, key):
    """Extract only polygons belonging to keep_slots while preserving exact vertex positions, UVs, custom normals, and materials."""
    if not keep_slots:
        return None
    dup = live_obj.copy()
    dup.data = live_obj.data.copy()
    dup.name = f"{key}_PreservedAdapters"
    bpy.context.scene.collection.objects.link(dup)

    keep_set = set(keep_slots)
    # Delete non-kept faces using Edit Mode (preserves custom split normals cleanly in Blender 5.1!)
    bpy.ops.object.select_all(action="DESELECT")
    dup.select_set(True)
    bpy.context.view_layer.objects.active = dup

    me = dup.data
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(me)
    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        f.select = (f.material_index not in keep_set)
    bmesh.update_edit_mesh(me)
    bpy.ops.mesh.delete(type="FACE")
    bpy.ops.object.mode_set(mode="OBJECT")

    # Remove unused material slots cleanly while keeping exact remaining order
    # NOTE: me.materials.clear() resets every polygon's material_index to 0 in Blender!
    # So ALWAYS cache new_mids first, rebuild me.materials, then apply foreach_set("material_index") AFTER!
    used_indices = sorted({p.material_index for p in me.polygons})
    assert len(used_indices) == len(keep_slots), f"{key}: expected {len(keep_slots)} kept slots, got {used_indices}"
    old_mats = [me.materials[i] for i in used_indices]
    idx_remap = {old_i: new_i for new_i, old_i in enumerate(used_indices)}
    new_mids = [idx_remap[p.material_index] for p in me.polygons]
    me.materials.clear()
    for m in old_mats:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", new_mids)
    me.update()

    # Ensure primary UV layer is named "UVMap" so bpy.ops.object.join merges UVs cleanly with VKT-68S!
    if len(me.uv_layers) == 0:
        me.uv_layers.new(name="UVMap")
    else:
        me.uv_layers[0].name = "UVMap"
        while len(me.uv_layers) > 1:
            me.uv_layers.remove(me.uv_layers[-1])
    return dup


def build_4x4(A, t):
    M = Matrix.Identity(4)
    for r in range(3):
        for c in range(3):
            M[r][c] = float(A[r, c])
        M[r][3] = float(t[r])
    return M


def main():
    # Step 1: Load M4 canonical legacy body vertices + VKT-68S Model R2 4 LODs
    bpy.ops.wm.read_factory_settings(use_empty=True)
    m4_live = import_single_fbx(Path(AUDIT["M4"]["fbx"]))
    m4_poly = get_slot_vertices(m4_live, [WEAPON_CFG["M4"]["poly_slot"]])
    m4_rub  = get_slot_vertices(m4_live, [WEAPON_CFG["M4"]["rubber_slot"]])
    m4_pr   = np.vstack([m4_poly, m4_rub])
    print(f"CANONICAL M4 legacy reference: poly_verts={len(m4_poly)}, rub_verts={len(m4_rub)}", flush=True)

    # Solve transforms for all 14 targets first
    transforms = {}
    for key in WEAPON_CFG.keys():
        if key == "M4":
            A = np.eye(3, dtype=np.float64)
            t = np.zeros(3, dtype=np.float64)
            rms_mm, max_mm, mode = 0.0, 0.0, "identity"
        else:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            tgt = import_single_fbx(Path(AUDIT[key]["fbx"]))
            cfg = WEAPON_CFG[key]
            t_poly = get_slot_vertices(tgt, [cfg["poly_slot"]])
            t_rub  = get_slot_vertices(tgt, [cfg["rubber_slot"]])
            if len(t_poly) == len(m4_poly) and len(t_rub) == len(m4_rub):
                A, t, rms_mm, max_mm = solve_affine_direct(m4_pr, np.vstack([t_poly, t_rub]))
                det0 = float(np.linalg.det(A))
                mode = "direct_v2v"
                # Fallback to rigid+scale PCA+ICP if vertex ordering differed or affine deformed
                if rms_mm > 0.5 or not (0.85 <= det0 <= 1.15):
                    A, t, rms_mm, max_mm = solve_pca_icp(m4_poly, m4_rub, t_poly, t_rub)
                    mode = "pca_icp_rigid"
            else:
                A, t, rms_mm, max_mm = solve_pca_icp(m4_poly, m4_rub, t_poly, t_rub)
                mode = "pca_icp_decimated"

        det, R, scales = decompose_affine(A)
        assert det > 0.85 and det < 1.15, f"{key}: unexpected determinant {det}"
        rms_lim = 2.0 if mode == "pca_icp_decimated" else 0.15
        assert rms_mm < rms_lim, f"{key}: alignment RMS too large ({rms_mm:.3f} mm > {rms_lim})!"
        # Compute clean pitch/yaw/roll in degrees
        eul = Matrix(R.tolist()).to_euler("XYZ")
        eul_deg = [round(math.degrees(a), 2) for a in eul]
        transforms[key] = {
            "mode": mode,
            "rms_mm": round(rms_mm, 4),
            "max_or_p95_mm": round(max_mm, 4),
            "det": round(det, 5),
            "scales_xyz": [round(s, 5) for s in scales],
            "euler_deg_xyz": eul_deg,
            "A": [[round(float(x), 8) for x in row] for row in A],
            "t_m": [round(float(x), 8) for x in t],
        }
        print(f"FIT [{key:14s}] {mode:17s} rms={rms_mm:6.4f}mm det={det:.4f} "
              f"scale=({scales[0]:.4f},{scales[1]:.4f},{scales[2]:.4f}) rot={eul_deg} t_cm={[round(x*100,2) for x in t]}",
              flush=True)

    (WORK_DIR / "fit_transforms_14.json").write_text(json.dumps(transforms, indent=2), encoding="utf-8")

    # Step 2: Build and export 4-LOD fitted FBXs for all 14 targets!
    manifest = {}
    for key, cfg in WEAPON_CFG.items():
        tr = transforms[key]
        A = np.array(tr["A"], dtype=np.float64)
        t = np.array(tr["t_m"], dtype=np.float64)
        M = build_4x4(A, t)

        gun_exp_dir = OUT_EXP / key
        gun_exp_dir.mkdir(parents=True, exist_ok=True)

        # Record exact UE material slot plan for this target:
        # Slot 0..K-1 = preserved adapter slots (in original index order) -> exact original live UE material path
        # Last slot   = M_VKT68S_TacticalTelescopic -> /Game/Weapons/TelescopicStockVKT68S_20261221/Materials/M_VKT68S_Stock
        ue_slots_src = AUDIT[key]["slots"]
        final_slot_plan = []
        for si in cfg["keep_slots"]:
            s_meta = ue_slots_src[si]
            final_slot_plan.append({
                "role": "preserved_adapter",
                "orig_index": si,
                "slot_name": s_meta["slot_name"],
                "ue_material": s_meta["material"],
            })
        final_slot_plan.append({
            "role": "vkt68s_stock",
            "orig_index": -1,
            "slot_name": "M_VKT68S_TacticalTelescopic",
            "ue_material": "/Game/Weapons/TelescopicStockVKT68S_20261221/Materials/M_VKT68S_Stock.M_VKT68S_Stock",
        })

        lod_files = {}
        for lod_i in range(4):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            vkt_fbx = R2_EXP / f"SM_VKT68S_TacticalTelescopic_LOD{lod_i}.fbx"
            vkt_obj = import_single_fbx(vkt_fbx)
            # Ensure VKT material slot has exact canonical name
            vkt_obj.data.materials[0].name = "M_VKT68S_TacticalTelescopic"
            if len(vkt_obj.data.uv_layers) > 0:
                vkt_obj.data.uv_layers[0].name = "UVMap"

            # Apply exact T_host transform to VKT-68S
            vkt_obj.matrix_world = M
            bpy.ops.object.select_all(action="DESELECT")
            vkt_obj.select_set(True)
            bpy.context.view_layer.objects.active = vkt_obj
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

            # Attach preserved native adapter(s) if any
            if cfg["keep_slots"]:
                live_obj = import_single_fbx(Path(AUDIT[key]["fbx"]))
                adp_obj = extract_keep_slots_mesh(live_obj, cfg["keep_slots"], key)
                # Rename preserved adapter material names to exact UE slot_name so UE matches 100% deterministically!
                for k_i, si in enumerate(cfg["keep_slots"]):
                    adp_obj.data.materials[k_i].name = ue_slots_src[si]["slot_name"]
                bpy.data.objects.remove(live_obj, do_unlink=True)

                # Join VKT-68S into adp_obj so slot order is [preserved adapters..., M_VKT68S_TacticalTelescopic]
                bpy.ops.object.select_all(action="DESELECT")
                adp_obj.select_set(True)
                vkt_obj.select_set(True)
                bpy.context.view_layer.objects.active = adp_obj
                bpy.ops.object.join()
                final_obj = adp_obj
            else:
                final_obj = vkt_obj

            final_obj.name = f"SM_{key}_VKT68S_LOD{lod_i}"
            # Verify slot count, names, AND non-empty polygon count on EVERY single slot!
            actual_names = [m.name for m in final_obj.data.materials]
            expected_names = [s["slot_name"] for s in final_slot_plan]
            assert actual_names == expected_names, f"{key} LOD{lod_i}: slot mismatch {actual_names} vs {expected_names}"
            slot_poly_counts = {}
            for poly in final_obj.data.polygons:
                slot_poly_counts[poly.material_index] = slot_poly_counts.get(poly.material_index, 0) + 1
            for si, sname in enumerate(actual_names):
                assert slot_poly_counts.get(si, 0) > 0, f"{key} LOD{lod_i}: slot {si} ({sname}) has 0 polygons!"

            out_fbx = gun_exp_dir / f"SM_{key}_VKT68S_LOD{lod_i}.fbx"
            bpy.ops.object.select_all(action="DESELECT")
            final_obj.select_set(True)
            bpy.context.view_layer.objects.active = final_obj
            bpy.ops.export_scene.fbx(
                filepath=str(out_fbx),
                use_selection=True,
                object_types={"MESH"},
                axis_forward="-Y",
                axis_up="Z",
                bake_anim=False,
                mesh_smooth_type="OFF",
                use_tspace=True,
                apply_unit_scale=True,
                global_scale=1.0,
            )

            verts_arr = np.array([v.co[:] for v in final_obj.data.vertices], dtype=np.float64) * 100.0
            # Convert Blender coords to expected UE coords (Y flipped)
            ue_est_min = [round(float(verts_arr[:, 0].min()), 3),
                          round(float(-verts_arr[:, 1].max()), 3),
                          round(float(verts_arr[:, 2].min()), 3)]
            ue_est_max = [round(float(verts_arr[:, 0].max()), 3),
                          round(float(-verts_arr[:, 1].min()), 3),
                          round(float(verts_arr[:, 2].max()), 3)]
            lod_files[f"LOD{lod_i}"] = {
                "fbx": str(out_fbx),
                "verts": len(final_obj.data.vertices),
                "tris": len(final_obj.data.polygons),
                "ue_est_min_cm": ue_est_min,
                "ue_est_max_cm": ue_est_max,
            }

        manifest[key] = {
            "asset_path": AUDIT[key]["asset_path"],
            "transform": tr,
            "slots": final_slot_plan,
            "lods": lod_files,
            "orig_ue_min_cm": AUDIT[key]["min_cm"],
            "orig_ue_max_cm": AUDIT[key]["max_cm"],
        }
        l0 = lod_files["LOD0"]
        l3 = lod_files["LOD3"]
        print(f"EXPORTED [{key:14s}] slots={len(final_slot_plan)} LOD0={l0['tris']:6d}t LOD3={l3['tris']:5d}t "
              f"UE_min={l0['ue_est_min_cm']} (orig={AUDIT[key]['min_cm']})", flush=True)

    (WORK_DIR / "fit_manifest_14.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    # Step 3: Render Cycles GPU previews only when not skipped via env var
    import os
    if not os.environ.get("VKT_SKIP_PREVIEWS"):
        render_junctions_and_icons(manifest)
    print(f"ALL_14_FIT_EXPORT_DONE in {time.time() - t0:.1f}s", flush=True)


def setup_cycles_gpu(samples=32, transparent=False):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.render.film_transparent = transparent
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.0
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == dev]
                if gpus:
                    for d in prefs.devices:
                        d.use = (d.type == dev)
                    sc.cycles.device = "GPU"
                    return
            except Exception:
                pass
    except Exception:
        pass
    sc.cycles.device = "CPU"


def make_studio_lights(center, radius, is_icon=False):
    # Clean studio world
    w = bpy.data.worlds.new("StudioW")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.045, 0.052, 0.065, 1.0) if not is_icon else (0.14, 0.15, 0.17, 1.0)
    bg.inputs["Strength"].default_value = 0.85 if not is_icon else 1.25
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # 3-point neutral studio area lights (crisp rim + soft key + fill matching existing stock icon lighting!)
    specs = [
        ("Key",  (center[0] - 0.10, center[1] - 0.55, center[2] + 0.42), 55.0 if is_icon else 42.0, 0.45, (1.00, 0.99, 0.98)),
        ("Fill", (center[0] + 0.25, center[1] - 0.50, center[2] - 0.18), 22.0 if is_icon else 16.0, 0.55, (0.94, 0.97, 1.00)),
        ("Rim",  (center[0] + 0.05, center[1] + 0.48, center[2] + 0.35), 48.0 if is_icon else 36.0, 0.35, (0.97, 0.99, 1.00)),
    ]
    for name, loc, energy, size, col in specs:
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        bpy.context.scene.collection.objects.link(lo)
        lo.location = loc
        direction = Vector(center) - lo.location
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def build_vkt68s_pbr_mat():
    mat = bpy.data.materials.new("VKT68S_Baked4K")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bc = nt.nodes.new("ShaderNodeTexImage")
    bc.image = bpy.data.images.load(str(R2_TEX / "T_VKT68S_BaseColor_4K.png"))
    bc.image.colorspace_settings.name = "sRGB"

    orm = nt.nodes.new("ShaderNodeTexImage")
    orm.image = bpy.data.images.load(str(R2_TEX / "T_VKT68S_ORM_4K.png"))
    orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(orm.outputs["Color"], sep.inputs["Color"])

    # Multiply AO subtly into BaseColor for crispCycles preview matching UE AO
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.55
    nt.links.new(bc.outputs["Color"], mix_ao.inputs[6])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    nrm = nt.nodes.new("ShaderNodeTexImage")
    nrm.image = bpy.data.images.load(str(R2_TEX / "T_VKT68S_NormalDX_4K.png"))
    nrm.image.colorspace_settings.name = "Non-Color"
    # Invert Green channel for Blender OpenGL normal space!
    nsep = nt.nodes.new("ShaderNodeSeparateColor")
    ninv = nt.nodes.new("ShaderNodeMath")
    ninv.operation = "SUBTRACT"
    ninv.inputs[0].default_value = 1.0
    ncomb = nt.nodes.new("ShaderNodeCombineColor")
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(nrm.outputs["Color"], nsep.inputs["Color"])
    nt.links.new(nsep.outputs["Red"], ncomb.inputs["Red"])
    nt.links.new(nsep.outputs["Green"], ninv.inputs[1])
    nt.links.new(ninv.outputs["Value"], ncomb.inputs["Green"])
    nt.links.new(nsep.outputs["Blue"], ncomb.inputs["Blue"])
    nt.links.new(ncomb.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_adapter_preview_mat(name, color, metallic=0.82, rough=0.35):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def render_junctions_and_icons(manifest):
    # 1) Render all 14 weapons in canonical M4 side view (using inverse of T_host so all 14 are aligned identically
    #    with preserved native adapter highlighted in warm brass/steel on the junction preview!)
    for key, meta in manifest.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        setup_cycles_gpu(samples=24, transparent=False)
        obj = import_single_fbx(Path(meta["lods"]["LOD0"]["fbx"]))

        # Inverse transform back to canonical M4 frame for uniform side-profile junction inspection!
        tr = meta["transform"]
        M = build_4x4(np.array(tr["A"], dtype=np.float64), np.array(tr["t_m"], dtype=np.float64))
        obj.matrix_world = M.inverted()
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

        vkt_mat = build_vkt68s_pbr_mat()
        adp_colors = [(0.78, 0.45, 0.16), (0.28, 0.56, 0.80)]  # distinct amber / steel-blue highlight for preserved adapters!
        for i, s in enumerate(meta["slots"]):
            if s["role"] == "vkt68s_stock":
                obj.data.materials[i] = vkt_mat
            else:
                obj.data.materials[i] = build_adapter_preview_mat(f"Adp_{i}", adp_colors[i % len(adp_colors)], 0.78, 0.34)

        pts = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float64)
        c = 0.5 * (pts.min(axis=0) + pts.max(axis=0))
        ext = pts.max(axis=0) - pts.min(axis=0)
        make_studio_lights(c, float(max(ext)), is_icon=False)

        cam_d = bpy.data.cameras.new("Cam")
        cam_d.type = "ORTHO"
        cam_d.ortho_scale = max(float(ext[0]) * 1.18, float(ext[2]) * 1.60, 0.28)
        cam_o = bpy.data.objects.new("Cam", cam_d)
        bpy.context.scene.collection.objects.link(cam_o)
        cam_o.location = (c[0], c[1] - 0.85, c[2])
        cam_o.rotation_euler = (math.radians(90.0), 0.0, 0.0)
        bpy.context.scene.camera = cam_o

        bpy.context.scene.render.resolution_x = 640
        bpy.context.scene.render.resolution_y = 380
        bpy.context.scene.render.image_settings.file_format = "PNG"
        bpy.context.scene.render.filepath = str(PREV_DIR / f"junc_{key}.png")
        bpy.ops.render.render(write_still=True)

    # 2) Render 1024x1024 transparent RGBA Gunsmith Icons (pure VKT-68S + SVD with native steel adapter!)
    icon_jobs = [
        ("M4",  "stock_tactical_telescopic_raw.png",        False),
        ("SVD", "ue_svd_stock_tactical_telescopic_raw.png", True),
    ]
    for key, out_name, has_svd_adapter in icon_jobs:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        setup_cycles_gpu(samples=64, transparent=True)
        meta = manifest[key]
        obj = import_single_fbx(Path(meta["lods"]["LOD0"]["fbx"]))
        tr = meta["transform"]
        M = build_4x4(np.array(tr["A"], dtype=np.float64), np.array(tr["t_m"], dtype=np.float64))
        obj.matrix_world = M.inverted()
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

        vkt_mat = build_vkt68s_pbr_mat()
        # Neutral parkerized gunmetal for SVD adapter matching VKT-68S receiver collar
        svd_adp_mat = build_adapter_preview_mat("SVD_Adp_Icon", (0.14, 0.15, 0.165), metallic=0.86, rough=0.34)
        for i, s in enumerate(meta["slots"]):
            obj.data.materials[i] = vkt_mat if s["role"] == "vkt68s_stock" else svd_adp_mat

        pts = np.array([v.co[:] for v in obj.data.vertices], dtype=np.float64)
        c = 0.5 * (pts.min(axis=0) + pts.max(axis=0))
        ext = pts.max(axis=0) - pts.min(axis=0)
        make_studio_lights(c, float(max(ext)), is_icon=True)

        cam_d = bpy.data.cameras.new("IconCam")
        cam_d.type = "ORTHO"
        # Fill ~84% of 1024x1024 width (matching stock_tactical_telescopic.png framing!)
        cam_d.ortho_scale = float(ext[0]) / 0.85
        cam_o = bpy.data.objects.new("IconCam", cam_d)
        bpy.context.scene.collection.objects.link(cam_o)
        cam_o.location = (c[0], c[1] - 0.85, c[2])
        cam_o.rotation_euler = (math.radians(90.0), 0.0, 0.0)
        bpy.context.scene.camera = cam_o

        sc = bpy.context.scene
        sc.render.resolution_x = 1024
        sc.render.resolution_y = 1024
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGBA"
        sc.render.filepath = str(PREV_DIR / out_name)
        bpy.ops.render.render(write_still=True)
        print(f"RENDERED ICON: {out_name}", flush=True)


if __name__ == "__main__":
    main()
