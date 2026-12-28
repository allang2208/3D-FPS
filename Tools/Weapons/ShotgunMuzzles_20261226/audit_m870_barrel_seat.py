r"""Read-only UE 5.8 -NullRHI exact vertex & socket audit for M870 (`SK_M870_MW19_Manny`, `SK_M870_V7`, `SM_M870_ExtendedTube`)
and Super90 (`SK_Super90_MW19_Manny`, `SK_Super90_V7`) in pure Python + GeometryScript!
"""
import json
from pathlib import Path
import unreal as u

OUT = Path(r"D:\FPS3D\FPSGAME\Work\ShotgunMuzzles_20261226\Audit\m870_barrel_audit.json")
OUT.parent.mkdir(parents=True, exist_ok=True)

actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
AU = u.GeometryScript_AssetUtils
MQ = u.GeometryScript_MeshQueries
LU = u.GeometryScript_List


def dm_verts(dm):
    _, vlist, _ = MQ.get_all_vertex_positions(dm, False)
    arr = LU.convert_vector_list_to_array(vlist)
    return [(float(v.x), float(v.y), float(v.z)) for v in arr]


def inspect_sk(path):
    sk = u.load_asset(path)
    if not sk:
        return {"error": f"missing {path}"}
    act = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    comp = act.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk)

    socks = {}
    for sn in ("WPN_root", "WPN_SOCKET_Muzzle", "WPN_FrontSight", "WPN_RearSight", "WPN_Barrel", "Muzzle"):
        if comp.does_socket_exist(sn):
            xf = comp.get_socket_transform(sn, u.RelativeTransformSpace.RTS_COMPONENT)
            r = xf.rotation.rotator()
            socks[sn] = {
                "loc_cm": [round(float(xf.translation.x), 5), round(float(xf.translation.y), 5), round(float(xf.translation.z), 5)],
                "rot_rpy_deg": [round(float(r.roll), 3), round(float(r.pitch), 3), round(float(r.yaw), 3)],
                "scale": [round(float(xf.scale3d.x), 5), round(float(xf.scale3d.y), 5), round(float(xf.scale3d.z), 5)],
            }
    mats = [str(m.material_slot_name) for m in sk.materials]
    act.destroy_actor()

    dm = u.DynamicMesh()
    AU.copy_mesh_from_skeletal_mesh(sk, dm, u.GeometryScriptCopyMeshFromAssetOptions(), u.GeometryScriptMeshReadLOD(lod_index=0))
    pts = dm_verts(dm)

    mz = socks["WPN_SOCKET_Muzzle"]["loc_cm"] if "WPN_SOCKET_Muzzle" in socks else [0.0, min(p[1] for p in pts), 0.0]
    near = [p for p in pts if abs(p[0] - mz[0]) < 4.5 and abs(p[2] - mz[2]) < 7.5 and p[1] < mz[1] + 8.0]
    y_min = min(p[1] for p in near) if near else min(p[1] for p in pts)
    tip_band = [p for p in near if p[1] <= y_min + 0.35]

    tip_info = {}
    if tip_band:
        xs = [p[0] for p in tip_band]
        zs = [p[2] for p in tip_band]
        tip_info = {
            "y_min_cm": round(y_min, 5),
            "tip_band_cnt": len(tip_band),
            "tip_x_minmax": [round(min(xs), 4), round(max(xs), 4)],
            "tip_z_minmax": [round(min(zs), 4), round(max(zs), 4)],
            "tip_x_center": round(0.5 * (min(xs) + max(xs)), 5),
            "tip_z_center": round(0.5 * (min(zs) + max(zs)), 5),
            "tip_width_cm": round(max(xs) - min(xs), 4),
            "tip_height_cm": round(max(zs) - min(zs), 4),
        }

    slices = []
    for dy in (0.0, 0.25, 0.5, 1.0, 2.0, 4.0, 6.0):
        sl = [p for p in near if abs(p[1] - (y_min + dy)) <= 0.18]
        if sl:
            xs = [p[0] for p in sl]
            zs = [p[2] for p in sl]
            slices.append({
                "y_cm": round(y_min + dy, 3),
                "cnt": len(sl),
                "x_minmax": [round(min(xs), 4), round(max(xs), 4)],
                "z_minmax": [round(min(zs), 4), round(max(zs), 4)],
            })

    return {
        "asset": path,
        "verts": len(pts),
        "sockets": socks,
        "tip_info": tip_info,
        "front_slices": slices,
        "materials": mats,
    }


def inspect_sm(path):
    sm = u.load_asset(path)
    if not sm:
        return {"error": f"missing {path}"}
    bb = sm.get_bounding_box()
    return {
        "asset": path,
        "min_cm": [round(float(bb.min.x), 5), round(float(bb.min.y), 5), round(float(bb.min.z), 5)],
        "max_cm": [round(float(bb.max.x), 5), round(float(bb.max.y), 5), round(float(bb.max.z), 5)],
        "size_cm": [round(float(bb.max.x - bb.min.x), 5), round(float(bb.max.y - bb.min.y), 5), round(float(bb.max.z - bb.min.z), 5)],
    }


rep = {
    "M870_MW19":       inspect_sk("/Game/Weapons/M870_MW19_20261222/SK_M870_MW19_Manny"),
    "M870_V7":         inspect_sk("/Game/Weapons/M870/Tactical20261015/SK_M870_V7"),
    "M870_ExtTube":    inspect_sm("/Game/Weapons/M870/ExtendedTube20261017/Meshes/SM_M870_ExtendedTube"),
    "Super90_MW19":    inspect_sk("/Game/Weapons/Super90_MW22_20261222/SK_Super90_MW19_Manny"),
    "Super90_V7":      inspect_sk("/Game/Weapons/Super90/Cransh20261006/SK_Super90_V7"),
    "Super90_ExtTube": inspect_sm("/Game/Weapons/Super90/ExtendedTube20261015/Meshes/SM_Super90_ExtendedTube"),
}
OUT.write_text(json.dumps(rep, indent=2), encoding="utf-8")
u.log("M870_BARREL_AUDIT_DONE " + str(OUT))
