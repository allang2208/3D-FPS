"""Headless UE 5.8 -NullRHI geometry & mount probe for all 12 weapons supporting stable_antislip_reargrip.

Pure Python stdlib (no numpy dependency inside UE embedded Python).
Writes exact bounds, material slots, mount frames, and float32 binary point clouds
into D:/FPS3D/FPSGAME/Work/StableRearGripReplace_20261214/probe/.
"""

from __future__ import annotations

import array
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import unreal as u

OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Work\StableRearGripReplace_20261214\probe")
OUT_DIR.mkdir(parents=True, exist_ok=True)

HERO_GRIP = "/Game/Weapons/M4/EnergyAccelerator_20261213/Attachments/SM_M4_EnergyAccel_RearGrip"

TARGETS: List[Dict[str, Any]] = [
    {
        "key": "m4a1",
        "mount_mode": "wpn_root_cm",
        "old_stable": "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/M4/SM_StableAntiSlipRearGrip",
        "ref_balanced": "/Game/Weapons/RearGripFinish20260913/M4/balanced/Seam20260914/SM_BalancedRearGrip",
        "hosts": [
            ("factory", "/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416"),
            ("frost", "/Game/Weapons/M4/FrostArcane_20261213/SK_M4_FrostArcane_HK416"),
            ("energy", "/Game/Weapons/M4/EnergyAccelerator_20261213/SK_M4_EnergyAccelerator_HK416"),
        ],
    },
    {
        "key": "akm",
        "mount_mode": "wpn_root_cm",
        "old_stable": "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/AKM/SM_StableAntiSlipRearGrip",
        "ref_balanced": "/Game/Weapons/RearGripFinish20260913/AKM/balanced/SM_BalancedRearGrip",
        "hosts": [
            ("factory", "/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative"),
            ("blackfalcon", "/Game/Weapons/AKMBlackFalcon/R2/SK_AKM_BlackFalcon_FactoryIrons"),
        ],
    },
    {
        "key": "qbz191",
        "mount_mode": "wpn_root_cm",
        "old_stable": "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/QBZ191/SM_StableAntiSlipRearGrip",
        "ref_balanced": "/Game/Weapons/RearGripFinish20260913/QBZ191/balanced/SM_BalancedRearGrip",
        "hosts": [
            ("factory", "/Game/Weapons/QBZ191/RearGrip20260913/SK_QBZ191_Manny"),
        ],
    },
    {
        "key": "hk416",
        "mount_mode": "bind_space_cm",
        "old_stable": "/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_stable_antislip_reargrip",
        "ref_balanced": "/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_balanced_reargrip",
        "hosts": [
            ("factory", "/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny"),
            ("silenthunter", "/Game/Weapons/HK416/SilentHunter_20261214/SK_HK416_SilentHunter_Manny"),
        ],
    },
    {
        "key": "m16a2",
        "mount_mode": "wpn_root_cm",
        "old_stable": "/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes/SM_M16_stable_antislip_reargrip",
        "ref_balanced": "/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes/SM_M16_balanced_reargrip",
        "hosts": [
            ("factory", "/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny"),
        ],
    },
    {
        "key": "a762",
        "mount_mode": "wpn_root_cm",
        "old_stable": "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_stable_antislip_reargrip",
        "ref_balanced": "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_balanced_reargrip",
        "hosts": [
            ("factory", "/Game/Weapons/A762/Integrated20260920/SK_A762_Manny"),
            ("emrail", "/Game/Weapons/A762/V2_20261209/EMRail/SK_A762_EMRail_Manny"),
        ],
    },
    {
        "key": "pkm",
        "mount_mode": "wpn_root_cm",
        "old_stable": "/Game/Weapons/PKMLowpoly20260922/Accessories14/Meshes/SM_PKM_stable_antislip_reargrip",
        "ref_balanced": "/Game/Weapons/PKMLowpoly20260922/Accessories14/Meshes/SM_PKM_balanced_reargrip",
        "hosts": [
            ("factory", "/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular"),
        ],
    },
    {
        "key": "lmg201",
        "mount_mode": "wpn_root_cm",
        "old_stable": "/Game/Weapons/LMG201/Accessories22/Meshes/SM_LMG201_stable_antislip_reargrip",
        "ref_balanced": "/Game/Weapons/LMG201/Accessories22/Meshes/SM_LMG201_balanced_reargrip",
        "hosts": [
            ("factory", "/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10"),
        ],
    },
    {
        "key": "m249",
        "mount_mode": "wpn_root_cm",
        "old_stable": "/Game/Weapons/M249/CommonParts20261108/Meshes/SM_M249_stable_antislip_reargrip",
        "ref_balanced": "/Game/Weapons/M249/CommonParts20261108/Meshes/SM_M249_balanced_reargrip",
        "hosts": [
            ("factory", "/Game/Weapons/M249/SK_M249_V7"),
        ],
    },
    {
        "key": "super90",
        "mount_mode": "bind_space_cm",
        "old_stable": "/Game/Weapons/Super90/RearGrips20261012/Meshes/SM_Super90_stable_antislip_reargrip",
        "ref_balanced": "/Game/Weapons/Super90/RearGrips20261012/Meshes/SM_Super90_balanced_reargrip",
        "hosts": [
            ("factory", "/Game/Weapons/Super90/Cransh20261006/SK_Super90_V7"),
        ],
    },
    {
        "key": "saiga12k",
        "mount_mode": "wpn_root_cm",
        "old_stable": "/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_stable_antislip_reargrip",
        "ref_balanced": "/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_balanced_reargrip",
        "hosts": [
            ("factory", "/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny"),
        ],
    },
    {
        "key": "m24_standard",
        "mount_mode": "m24_mount",
        "old_stable": "/Game/Weapons/M24/RearGrip20261029/Meshes/SM_M24_stable_antislip_reargrip",
        "ref_balanced": "/Game/Weapons/M24/RearGrip20261029/Meshes/SM_M24_balanced_reargrip",
        "hosts": [
            ("factory", "/Game/Weapons/M24/MotionMagazine20261027/SK_M24_MotionV9"),
        ],
    },
    {
        "key": "m24_skeleton",
        "mount_mode": "m24_skeleton",
        "old_stable": "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_PistolGrip_stable",
        "ref_balanced": "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_PistolGrip_balanced",
        "hosts": [
            ("receiver_stock", "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_ReceiverStock_Native"),
        ],
    },
]

AU = u.GeometryScript_AssetUtils
Q = u.GeometryScript_MeshQueries
LU = u.GeometryScript_List


def pick(result, cls):
    if isinstance(result, tuple):
        for item in result:
            if isinstance(item, cls):
                return item
    return result


def dm_to_flat_pts(dm: u.DynamicMesh) -> List[Tuple[float, float, float]]:
    res = Q.get_all_vertex_positions(dm, True)
    vlist = pick(res, u.GeometryScriptVectorList)
    vecs = LU.convert_vector_list_to_array(vlist)
    return [(float(v.x), float(v.y), float(v.z)) for v in vecs]


def is_factory_grip_slot(slot_name: str) -> bool:
    low = slot_name.lower()
    return (
        "grip_default" in low
        or "factoryreargrip" in low
        or "factory_reargrip" in low
        or "pistolgrip" in low
        or "saiga12k_reargrip" in low
        or "hand_grip" in low
    )


def bounds_of(pts: List[Tuple[float, float, float]]):
    if not pts:
        return None, None, None
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    zs = [p[2] for p in pts]
    mn = [round(min(xs), 3), round(min(ys), 3), round(min(zs), 3)]
    mx = [round(max(xs), 3), round(max(ys), 3), round(max(zs), 3)]
    ext = [round(mx[i] - mn[i], 3) for i in range(3)]
    return mn, mx, ext


def save_pts_f32(path: Path, pts: List[Tuple[float, float, float]]) -> None:
    buf = array.array("f")
    for x, y, z in pts:
        buf.append(x)
        buf.append(y)
        buf.append(z)
    path.write_bytes(buf.tobytes())


def probe_sm(asset_path: str) -> Tuple[List[Tuple[float, float, float]], Dict[str, Any]]:
    sm = u.load_asset(asset_path)
    if not sm or not isinstance(sm, u.StaticMesh):
        return [], {"error": f"missing StaticMesh: {asset_path}"}
    dm = u.DynamicMesh()
    opts = u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False)
    lod = u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA, lod_index=0)
    AU.copy_mesh_from_static_mesh(sm, dm, opts, lod)
    pts = dm_to_flat_pts(dm)
    mn, mx, ext = bounds_of(pts)
    mats = []
    for idx, slot in enumerate(sm.static_materials):
        mi = slot.material_interface
        mats.append({
            "idx": idx,
            "slot": str(slot.material_slot_name),
            "mat": mi.get_path_name() if mi else None,
        })
    return pts, {
        "asset": asset_path,
        "verts": len(pts),
        "tris": int(dm.get_triangle_count()),
        "lods": int(sm.get_num_lods()),
        "min": mn,
        "max": mx,
        "extent": ext,
        "materials": mats,
    }


def probe_host(asset_path: str, mode: str) -> Tuple[List[Tuple[float, float, float]], Dict[str, Any]]:
    asset = u.load_asset(asset_path)
    if not asset:
        return [], {"error": f"missing asset: {asset_path}"}
    if isinstance(asset, u.StaticMesh):
        return probe_sm(asset_path)
    if not isinstance(asset, u.SkeletalMesh):
        return [], {"error": f"unsupported asset: {asset_path}"}
    dm = u.DynamicMesh()
    opts = u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False)
    lod = u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA, lod_index=0)
    AU.copy_mesh_from_skeletal_mesh(asset, dm, opts, lod)
    slot_names = [str(m.material_slot_name) for m in asset.materials]
    skip_mids = {i for i, n in enumerate(slot_names) if is_factory_grip_slot(n)}
    # Also collect non-grip vertices (receiver/trigger-guard/tang) cleanly
    if skip_mids:
        all_tids = LU.convert_index_list_to_array(pick(Q.get_all_triangle_i_ds(dm), u.GeometryScriptIndexList))
        keep_vids = set()
        for tid in all_tids:
            ret = u.GeometryScript_Materials.get_triangle_material_id(dm, tid)
            mid = next(int(x) for x in ret if isinstance(x, int)) if isinstance(ret, tuple) else int(ret)
            if mid not in skip_mids:
                iv = pick(Q.get_triangle_indices(dm, tid), u.IntVector)
                keep_vids.add(int(iv.x)); keep_vids.add(int(iv.y)); keep_vids.add(int(iv.z))
        all_pts = dm_to_flat_pts(dm)
        pts = [all_pts[vid] for vid in keep_vids if 0 <= vid < len(all_pts)]
    else:
        pts = dm_to_flat_pts(dm)

    wpn_info: Dict[str, Any] = {}
    if mode == "wpn_root_cm":
        skc = u.SkeletalMeshComponent()
        skc.set_skeletal_mesh_asset(asset)
        bidx = skc.get_bone_index("WPN_root")
        if bidx >= 0:
            xf = skc.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT)
            tx, ty, tz = float(xf.translation.x), float(xf.translation.y), float(xf.translation.z)
            sx, sy, sz = float(xf.scale3d.x), float(xf.scale3d.y), float(xf.scale3d.z)
            vx = xf.rotation.rotate_vector(u.Vector(1, 0, 0))
            vy = xf.rotation.rotate_vector(u.Vector(0, 1, 0))
            vz = xf.rotation.rotate_vector(u.Vector(0, 0, 1))
            r00, r10, r20 = float(vx.x), float(vx.y), float(vx.z)
            r01, r11, r21 = float(vy.x), float(vy.y), float(vy.z)
            r02, r12, r22 = float(vz.x), float(vz.y), float(vz.z)
            inv_sx = 1.0 / max(1e-6, sx * 0.01)
            inv_sy = 1.0 / max(1e-6, sy * 0.01)
            inv_sz = 1.0 / max(1e-6, sz * 0.01)
            out_pts = []
            for px, py, pz in pts:
                dx, dy, dz = px - tx, py - ty, pz - tz
                lx = (dx * r00 + dy * r10 + dz * r20) * inv_sx
                ly = (dx * r01 + dy * r11 + dz * r21) * inv_sy
                lz = (dx * r02 + dy * r12 + dz * r22) * inv_sz
                out_pts.append((lx, ly, lz))
            pts = out_pts
            wpn_info = {
                "t": [round(tx, 4), round(ty, 4), round(tz, 4)],
                "s": [round(sx, 4), round(sy, 4), round(sz, 4)],
                "vx": [round(r00, 4), round(r10, 4), round(r20, 4)],
                "vy": [round(r01, 4), round(r11, 4), round(r21, 4)],
                "vz": [round(r02, 4), round(r12, 4), round(r22, 4)],
            }
    mn, mx, ext = bounds_of(pts)
    return pts, {
        "asset": asset_path,
        "verts": len(pts),
        "wpn_root": wpn_info,
        "min": mn,
        "max": mx,
    }


def main() -> None:
    report: Dict[str, Any] = {}
    hero_pts, hero_info = probe_sm(HERO_GRIP)
    report["hero_silver_vanguard"] = hero_info
    save_pts_f32(OUT_DIR / "hero_silver_vanguard.f32", hero_pts)
    print(f"HERO: ext={hero_info.get('extent')} min={hero_info.get('min')} max={hero_info.get('max')} tris={hero_info.get('tris')}")

    for entry in TARGETS:
        key = entry["key"]
        mode = entry["mount_mode"]
        rec: Dict[str, Any] = {"mount_mode": mode}
        old_pts, old_info = probe_sm(entry["old_stable"])
        bal_pts, bal_info = probe_sm(entry["ref_balanced"])
        rec["old_stable"] = old_info
        rec["ref_balanced"] = bal_info
        if old_pts:
            save_pts_f32(OUT_DIR / f"{key}_old.f32", old_pts)
        if bal_pts:
            save_pts_f32(OUT_DIR / f"{key}_bal.f32", bal_pts)

        mn = old_info.get("min")
        mx = old_info.get("max")
        rec["hosts"] = {}
        for hname, hpath in entry["hosts"]:
            hpts, hinfo = probe_host(hpath, mode)
            if hpts and mn and mx:
                cmin = [mn[0] - 8.0, mn[1] - 8.0, mn[2] - 8.0]
                cmax = [mx[0] + 8.0, mx[1] + 8.0, mx[2] + 8.0]
                cropped = [p for p in hpts if cmin[0] <= p[0] <= cmax[0] and cmin[1] <= p[1] <= cmax[1] and cmin[2] <= p[2] <= cmax[2]]
                save_pts_f32(OUT_DIR / f"{key}_host_{hname}.f32", cropped)
                hinfo["cropped_verts_near_grip"] = len(cropped)
            rec["hosts"][hname] = hinfo

        report[key] = rec
        print(
            f"[{key:13s}] mode={mode:13s} | old_ext={old_info.get('extent')} ({old_info.get('tris')}t) "
            f"| min={old_info.get('min')} max={old_info.get('max')} | bal_ext={bal_info.get('extent')}"
        )

    (OUT_DIR / "probe_summary.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("PROBE_ALL_12_COMPLETE")


if __name__ == "__main__":
    main()
