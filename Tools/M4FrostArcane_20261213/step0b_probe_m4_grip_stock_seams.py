"""Step 0b (Read-Only Seam Probe, Pure Python): Measure exact mating profiles in Blender WPN_root metres
for Factory M4A1 Body/Stock/Grip + ALL 6 aftermarket M4 stocks + ALL 4 aftermarket M4 rear grips!
"""
import json
import math
from pathlib import Path
import unreal as u

PROD = Path(r"F:\FPSGAMEData\ArtProduction\M4FrostArcane_20261213")
CONTRACTS = json.loads((PROD / "Contracts" / "m4_exact_contracts.json").read_text(encoding="utf-8"))
M = CONTRACTS["wpn_root_matrix_world"]


def invert_4x4(mat):
    # Pure Python Gauss-Jordan 4x4 inverse
    a = [list(map(float, row)) + [1.0 if i == j else 0.0 for j in range(4)] for i, row in enumerate(mat)]
    for i in range(4):
        piv = max(range(i, 4), key=lambda r: abs(a[r][i]))
        a[i], a[piv] = a[piv], a[i]
        d = a[i][i]
        for j in range(8):
            a[i][j] /= d
        for r in range(4):
            if r != i:
                f = a[r][i]
                for j in range(8):
                    a[r][j] -= f * a[i][j]
    return [row[4:] for row in a]


INV_M = invert_4x4(M)


def mul4(mat, x, y, z):
    return (
        mat[0][0] * x + mat[0][1] * y + mat[0][2] * z + mat[0][3],
        mat[1][0] * x + mat[1][1] * y + mat[1][2] * z + mat[1][3],
        mat[2][0] * x + mat[2][1] * y + mat[2][2] * z + mat[2][3],
    )


AU = u.GeometryScript_AssetUtils
Q = u.GeometryScript_MeshQueries
LU = u.GeometryScript_List
MATS = u.GeometryScript_Materials


def pick(res, cls):
    return next(x for x in res if isinstance(x, cls)) if isinstance(res, tuple) else res


def sk_to_blender_pts(sk_path, target_slots):
    sk = u.load_asset(sk_path)
    dm = u.DynamicMesh()
    AU.copy_mesh_from_skeletal_mesh(
        sk, dm,
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
    )
    slot_names = [str(m.material_slot_name) for m in sk.materials]
    wanted_idx = {i for i, n in enumerate(slot_names) if n in target_slots}
    all_tids = LU.convert_index_list_to_array(pick(Q.get_all_triangle_i_ds(dm), u.GeometryScriptIndexList))
    slot_verts = {i: set() for i in wanted_idx}
    for tid in all_tids:
        ret = MATS.get_triangle_material_id(dm, tid)
        mid = next(int(x) for x in ret if isinstance(x, int)) if isinstance(ret, tuple) else int(ret)
        if mid in wanted_idx:
            iv = pick(Q.get_triangle_indices(dm, tid), u.IntVector)
            slot_verts[mid].update((int(iv.x), int(iv.y), int(iv.z)))

    out = {}
    for mid, vset in slot_verts.items():
        pts = []
        for vid in vset:
            p = pick(Q.get_vertex_position(dm, vid), u.Vector)
            pts.append(mul4(INV_M, float(p.x) / 100.0, -float(p.y) / 100.0, float(p.z) / 100.0))
        out[slot_names[mid]] = pts
    return out


def sm_to_blender_pts(sm_path, rot_z_deg=0.0, loc_ue_m=(0.0, 0.0, 0.0)):
    sm = u.load_asset(sm_path)
    if not sm:
        return None
    dm = u.DynamicMesh()
    AU.copy_mesh_from_static_mesh(
        sm, dm,
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
    )
    nv = int(Q.get_vertex_count(dm))
    pts = []
    ang = math.radians(rot_z_deg)
    ca, sa = math.cos(ang), math.sin(ang)
    lx, ly, lz = loc_ue_m
    for vid in range(nv):
        p = pick(Q.get_vertex_position(dm, vid), u.Vector)
        x0, y0, z0 = float(p.x) * 0.01, float(p.y) * 0.01, float(p.z) * 0.01
        xr = x0 * ca - y0 * sa + lx
        yr = x0 * sa + y0 * ca + ly
        zr = z0 + lz
        pts.append((xr, -yr, zr))
    return pts


def profile_stock(pts):
    if not pts:
        return {"missing": True}
    y_min = min(p[1] for p in pts)
    y_max = max(p[1] for p in pts)
    front = [p for p in pts if p[1] <= y_min + 0.018]
    bins = []
    for k in range(10):
        ya = y_min + k * 0.005
        yb = ya + 0.005
        sl = [p for p in pts if ya <= p[1] <= yb]
        if sl:
            z0 = min(p[2] for p in sl)
            z1 = max(p[2] for p in sl)
            bins.append({
                "y_mm": [round(ya * 1000, 1), round(yb * 1000, 1)],
                "x_max_mm": round(max(abs(p[0]) for p in sl) * 1000, 2),
                "z_mm": [round(z0 * 1000, 2), round(z1 * 1000, 2)],
                "z_mid_mm": round((z0 + z1) * 500, 2),
            })
    return {
        "y_range_mm": [round(y_min * 1000, 2), round(y_max * 1000, 2)],
        "front_x_max_mm": round(max(abs(p[0]) for p in front) * 1000, 2),
        "front_z_mm": [round(min(p[2] for p in front) * 1000, 2), round(max(p[2] for p in front) * 1000, 2)],
        "front_slices": bins,
    }


def profile_grip(pts):
    if not pts:
        return {"missing": True}
    top = [p for p in pts if p[2] >= 0.004]
    bins = []
    for k in range(18):
        ya = -0.032 + k * 0.004
        yb = ya + 0.004
        sl = [p for p in top if ya <= p[1] <= yb]
        if sl:
            bins.append({
                "y_mm": [round(ya * 1000, 1), round(yb * 1000, 1)],
                "x_max_mm": round(max(abs(p[0]) for p in sl) * 1000, 2),
                "z_top_mm": round(max(p[2] for p in sl) * 1000, 2),
                "z_min_mm": round(min(p[2] for p in sl) * 1000, 2),
            })
    return {
        "top_y_range_mm": [round(min(p[1] for p in top) * 1000, 2), round(max(p[1] for p in top) * 1000, 2)] if top else None,
        "top_z_max_mm": round(max(p[2] for p in top) * 1000, 2) if top else None,
        "top_slices": bins,
    }


def profile_receiver_rear(pts):
    rear = [p for p in pts if p[1] >= -0.030]
    bins_low = []
    for k in range(18):
        ya = -0.032 + k * 0.004
        yb = ya + 0.004
        sl = [p for p in rear if ya <= p[1] <= yb and p[2] <= 0.056]
        if sl:
            bins_low.append({
                "y_mm": [round(ya * 1000, 1), round(yb * 1000, 1)],
                "x_max_mm": round(max(abs(p[0]) for p in sl) * 1000, 2),
                "z_mm": [round(min(p[2] for p in sl) * 1000, 2), round(max(p[2] for p in sl) * 1000, 2)],
            })
    tower = [p for p in rear if p[1] >= 0.015 and p[2] >= 0.045]
    tower_bins = []
    for k in range(14):
        ya = 0.015 + k * 0.005
        yb = ya + 0.005
        sl = [p for p in tower if ya <= p[1] <= yb]
        if sl:
            z0 = min(p[2] for p in sl)
            z1 = max(p[2] for p in sl)
            tower_bins.append({
                "y_mm": [round(ya * 1000, 1), round(yb * 1000, 1)],
                "x_max_mm": round(max(abs(p[0]) for p in sl) * 1000, 2),
                "z_mm": [round(z0 * 1000, 2), round(z1 * 1000, 2)],
                "z_mid_mm": round((z0 + z1) * 500, 2),
            })
    return {
        "y_max_mm": round(max(p[1] for p in pts) * 1000, 2),
        "lower_grip_seat": bins_low,
        "rear_buffer_tower": tower_bins,
    }


fac = sk_to_blender_pts("/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416", {"Body_001", "Classic_Stock_001", "Grip_Default_001"})
fro = sk_to_blender_pts("/Game/Weapons/M4/FrostArcane_20261213/SK_M4_FrostArcane_HK416", {"Body_001"})

stocks = {
    "factory_stock": fac["Classic_Stock_001"],
    "hk416_stock": sm_to_blender_pts("/Game/Weapons/HK416/ARParts20261001/M4/SM_416_Stock"),
    "legendary_adjustable_tactical_stock": sm_to_blender_pts("/Game/Weapons/LegendaryStock20261006/Fitted/SM_TacticalStock_M4"),
    "skeleton": sm_to_blender_pts("/Game/Weapons/ReferenceStock5080/SM_SkeletonStock", -90.0, (0.0, -0.0385, 0.0725)),
    "core_stock": sm_to_blender_pts("/Game/Weapons/CoreStock20260914/Meshy0914005605/M4/SM_CoreStock", -90.0, (0.0, -0.0385, 0.0725)),
    "qr_performance": sm_to_blender_pts("/Game/Weapons/QRPerformanceStock/Meshy20260913/M4/SM_PerformanceStock", -90.0, (0.0, -0.0385, 0.0725)),
    "tactical_telescopic": sm_to_blender_pts("/Game/Weapons/TacticalTelescopicStock20260914/M4/SM_TacticalTelescopicStock", -90.0, (0.0, -0.0385, 0.0725)),
}

grips = {
    "factory_grip": fac["Grip_Default_001"],
    "hk416_reargrip": sm_to_blender_pts("/Game/Weapons/HK416/ARParts20261001/M4/SM_416_RearGrip"),
    "phantom_reargrip": sm_to_blender_pts("/Game/Weapons/RearGripFinish20260913/M4/phantom/SM_PhantomRearGrip"),
    "stable_antislip_reargrip": sm_to_blender_pts("/Game/Weapons/StableAntiSlipRearGrip/Selected91727/M4/SM_StableAntiSlipRearGrip"),
    "balanced_reargrip": sm_to_blender_pts("/Game/Weapons/RearGripFinish20260913/M4/balanced/Seam20260914/SM_BalancedRearGrip"),
}

report = {
    "factory_body_rear": profile_receiver_rear(fac["Body_001"]),
    "frost_body_rear": profile_receiver_rear(fro["Body_001"]),
    "stocks": {k: profile_stock(v) for k, v in stocks.items()},
    "grips": {k: profile_grip(v) for k, v in grips.items()},
}

out_p = PROD / "Contracts" / "m4_grip_stock_seams.json"
out_p.write_text(json.dumps(report, indent=2), encoding="utf-8")
u.log(f"SEAM_PROBE_OK: {out_p}")
print("FACTORY_BODY_YMAX_MM:", report["factory_body_rear"]["y_max_mm"])
print("FROST_BODY_YMAX_MM:", report["frost_body_rear"]["y_max_mm"])
for k, v in report["stocks"].items():
    print(f"STOCK {k:36s}: y={v.get('y_range_mm')} front_z={v.get('front_z_mm')} x_max={v.get('front_x_max_mm')}")
for k, v in report["grips"].items():
    print(f"GRIP  {k:36s}: top_y={v.get('top_y_range_mm')} top_z_max={v.get('top_z_max_mm')}")
