"""Fast UE 5.8 -NullRHI probe to export exact host receiver geometry near the rear grip
in each weapon's exact attachment local space (using real RefSkeleton WPN_root bind transform).
Also dumps exact grip-body orientation vectors from old_stable & ref_balanced for all 12 weapons.
"""

from __future__ import annotations

import array
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

import unreal as u

OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Work\StableRearGripReplace_20261214\probe")
OUT_DIR.mkdir(parents=True, exist_ok=True)

AU = u.GeometryScript_AssetUtils
Q = u.GeometryScript_MeshQueries
LU = u.GeometryScript_List
MATS = u.GeometryScript_Materials
SUB = u.get_editor_subsystem(u.EditorActorSubsystem)


def pick(result, cls):
    if isinstance(result, tuple):
        for item in result:
            if isinstance(item, cls):
                return item
    return result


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


def save_pts_f32(path: Path, pts: List[Tuple[float, float, float]]) -> None:
    buf = array.array("f")
    for x, y, z in pts:
        buf.append(x)
        buf.append(y)
        buf.append(z)
    path.write_bytes(buf.tobytes())


def extract_host_near_grip(
    asset_path: str,
    mode: str,
    crop_min: List[float],
    crop_max: List[float],
) -> Tuple[List[Tuple[float, float, float]], Dict[str, Any]]:
    asset = u.load_asset(asset_path)
    if not asset:
        return [], {"error": f"missing {asset_path}"}

    dm = u.DynamicMesh()
    opts = u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False)
    lod = u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA, lod_index=0)

    if isinstance(asset, u.StaticMesh):
        AU.copy_mesh_from_static_mesh(asset, dm, opts, lod)
        vlist = pick(Q.get_all_vertex_positions(dm, True), u.GeometryScriptVectorList)
        vecs = LU.convert_vector_list_to_array(vlist)
        pts = [(float(v.x), float(v.y), float(v.z)) for v in vecs]
        cropped = [
            p for p in pts
            if crop_min[0] <= p[0] <= crop_max[0]
            and crop_min[1] <= p[1] <= crop_max[1]
            and crop_min[2] <= p[2] <= crop_max[2]
        ]
        return cropped, {"verts_total": len(pts), "cropped": len(cropped), "mode": "static"}

    AU.copy_mesh_from_skeletal_mesh(asset, dm, opts, lod)
    slot_names = [str(m.material_slot_name) for m in asset.materials]
    skip_mids = {i for i, n in enumerate(slot_names) if is_factory_grip_slot(n)}
    vlist = pick(Q.get_all_vertex_positions(dm, True), u.GeometryScriptVectorList)
    vecs = LU.convert_vector_list_to_array(vlist)
    all_pts = [(float(v.x), float(v.y), float(v.z)) for v in vecs]

    if skip_mids:
        all_tids = LU.convert_index_list_to_array(pick(Q.get_all_triangle_i_ds(dm), u.GeometryScriptIndexList))
        keep_vids = set()
        for tid in all_tids:
            ret = MATS.get_triangle_material_id(dm, tid)
            mid = next(int(x) for x in ret if isinstance(x, int)) if isinstance(ret, tuple) else int(ret)
            if mid not in skip_mids:
                iv = pick(Q.get_triangle_indices(dm, tid), u.IntVector)
                keep_vids.add(int(iv.x)); keep_vids.add(int(iv.y)); keep_vids.add(int(iv.z))
        pts = [all_pts[vid] for vid in keep_vids if 0 <= vid < len(all_pts)]
    else:
        pts = all_pts

    wpn_info: Dict[str, Any] = {}
    if mode == "wpn_root_cm":
        actor = SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
        try:
            skc = actor.skeletal_mesh_component
            skc.set_skeletal_mesh_asset(asset)
            xf = skc.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT)
            tx, ty, tz = float(xf.translation.x), float(xf.translation.y), float(xf.translation.z)
            sx, sy, sz = float(xf.scale3d.x), float(xf.scale3d.y), float(xf.scale3d.z)
            vx = xf.rotation.rotate_vector(u.Vector(1, 0, 0))
            vy = xf.rotation.rotate_vector(u.Vector(0, 1, 0))
            vz = xf.rotation.rotate_vector(u.Vector(0, 0, 1))
            r00, r10, r20 = float(vx.x), float(vx.y), float(vx.z)
            r01, r11, r21 = float(vy.x), float(vy.y), float(vy.z)
            r02, r12, r22 = float(vz.x), float(vz.y), float(vz.z)
            # Mount transform on WPN_root is RelativeScale = 0.01 -> 1 unit in StaticMesh = (sx * 0.01) cm in component space!
            inv_sx = 1.0 / max(1e-6, sx * 0.01)
            inv_sy = 1.0 / max(1e-6, sy * 0.01)
            inv_sz = 1.0 / max(1e-6, sz * 0.01)
            local_pts = []
            for px, py, pz in pts:
                dx, dy, dz = px - tx, py - ty, pz - tz
                lx = (dx * r00 + dy * r10 + dz * r20) * inv_sx
                ly = (dx * r01 + dy * r11 + dz * r21) * inv_sy
                lz = (dx * r02 + dy * r12 + dz * r22) * inv_sz
                local_pts.append((lx, ly, lz))
            pts = local_pts
            wpn_info = {
                "t": [round(tx, 4), round(ty, 4), round(tz, 4)],
                "s": [round(sx, 4), round(sy, 4), round(sz, 4)],
                "vx": [round(r00, 4), round(r10, 4), round(r20, 4)],
                "vy": [round(r01, 4), round(r11, 4), round(r21, 4)],
                "vz": [round(r02, 4), round(r12, 4), round(r22, 4)],
            }
        finally:
            actor.destroy_actor()

    cropped = [
        p for p in pts
        if crop_min[0] <= p[0] <= crop_max[0]
        and crop_min[1] <= p[1] <= crop_max[1]
        and crop_min[2] <= p[2] <= crop_max[2]
    ]
    return cropped, {
        "verts_total": len(pts),
        "cropped": len(cropped),
        "skipped_slots": [slot_names[i] for i in sorted(skip_mids)],
        "wpn_root": wpn_info,
    }


def main() -> None:
    summary = json.loads((OUT_DIR / "probe_summary.json").read_text(encoding="utf-8"))
    host_report: Dict[str, Any] = {}
    for key, rec in summary.items():
        if key == "hero_silver_vanguard" or key == "m24_standard":
            continue
        mode = rec["mount_mode"]
        mn = rec["old_stable"]["min"]
        mx = rec["old_stable"]["max"]
        cmin = [mn[0] - 5.0, mn[1] - 6.0, mn[2] - 2.0]
        cmax = [mx[0] + 5.0, mx[1] + 6.0, mx[2] + 6.0]
        host_report[key] = {}
        for hname, hinfo in rec["hosts"].items():
            pts, info = extract_host_near_grip(hinfo["asset"], mode, cmin, cmax)
            save_pts_f32(OUT_DIR / f"{key}_host_{hname}.f32", pts)
            host_report[key][hname] = info
            print(f"HOST [{key:12s}/{hname:12s}] cropped={info['cropped']:6d} wpn_s={info.get('wpn_root',{}).get('s')} skip={info.get('skipped_slots')}")
    (OUT_DIR / "host_receiver_probe.json").write_text(json.dumps(host_report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("HOST_RECEIVER_PROBE_COMPLETE")


if __name__ == "__main__":
    main()
