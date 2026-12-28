r"""Step 0: Read-only UE 5.8 (-NullRHI) exact geometry audit of:
  1. QJB-201 upgraded 4K bipod meshes (SM_LMG201_BipodBase, BipodLegA, BipodLegB)
     and their exact clamp saddle / hinge / leg bounds.
  2. All 6 LMG & Sniper host weapons (WPN_root space):
     - SK_LMG201_Cover10  (reference!)
     - SK_PKM_Manny_Modular (+ legacy SM_PKM_Bipod_Base)
     - SK_M249_V7 (+ legacy SM_M249_Bipod_Base)
     - SK_M24_MotionV9 + SM_M24_m24_advanced_action (+ legacy SM_M24_Bipod_Base)
     - SK_SVD_ModularStock
     - SK_SVCH_RealFoldingSights
Outputs JSON receipt to Work/UnifiedBipod201_20261226/Audit/bipod_seat_measurements.json.
"""
import json, math
from pathlib import Path
import unreal as u

OUT = Path(r"D:\FPS3D\FPSGAME\Work\UnifiedBipod201_20261226\Audit\bipod_seat_measurements.json")
OUT.parent.mkdir(parents=True, exist_ok=True)

actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
AU = u.GeometryScript_AssetUtils
MQ = u.GeometryScript_MeshQueries
LU = u.GeometryScript_List


def dm_verts(dm):
    _, vlist, _ = MQ.get_all_vertex_positions(dm, False)
    arr = LU.convert_vector_list_to_array(vlist)
    return [(float(v.x), float(v.y), float(v.z)) for v in arr]


def get_sm_verts(asset_path):
    sm = u.load_asset(asset_path)
    if not sm:
        return None, None
    dm = u.DynamicMesh()
    AU.copy_mesh_from_static_mesh(sm, dm, u.GeometryScriptCopyMeshFromAssetOptions(), u.GeometryScriptMeshReadLOD(lod_index=0))
    pts = dm_verts(dm)
    mats = [str(m.material_slot_name) for m in sm.static_materials]
    return pts, mats


def get_sk_verts_and_bones(asset_path):
    sk = u.load_asset(asset_path)
    if not sk:
        return None, None, None
    dm = u.DynamicMesh()
    AU.copy_mesh_from_skeletal_mesh(sk, dm, u.GeometryScriptCopyMeshFromAssetOptions(), u.GeometryScriptMeshReadLOD(lod_index=0))
    pts = dm_verts(dm)
    mats = [str(m.material_slot_name) for m in sk.materials]
    bones = {}
    actor = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    comp = actor.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk)
    for bname in ("WPN_root", "WPN_RearSight", "WPN_FrontSight", "WPN_SOCKET_Magazine", "WPN_SOCKET_Muzzle"):
        if comp.does_socket_exist(bname):
            tf = comp.get_socket_transform(bname, u.RelativeTransformSpace.RTS_COMPONENT)
            bones[bname] = {
                "loc": [round(float(tf.translation.x), 5), round(float(tf.translation.y), 5), round(float(tf.translation.z), 5)],
                "rot": [round(float(tf.rotation.x), 6), round(float(tf.rotation.y), 6), round(float(tf.rotation.z), 6), round(float(tf.rotation.w), 6)],
                "scale": [round(float(tf.scale3d.x), 5), round(float(tf.scale3d.y), 5), round(float(tf.scale3d.z), 5)],
            }
    actor.destroy_actor()
    return pts, mats, bones


def bbox(pts):
    if not pts:
        return None
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    zs = [p[2] for p in pts]
    return {
        "n": len(pts),
        "min": [round(min(xs), 4), round(min(ys), 4), round(min(zs), 4)],
        "max": [round(max(xs), 4), round(max(ys), 4), round(max(zs), 4)],
    }


def inv_tf_point(pt, bone):
    # Transform component-space pt into bone-local space (cm -> bone-local units)
    t = u.Transform(
        location=u.Vector(*bone["loc"]),
        rotation=u.Quat(*bone["rot"]).rotator(),
        scale=u.Vector(*bone["scale"]),
    )
    # Use UE Transform inverse directly with exact Quat!
    t = u.Transform()
    t.translation = u.Vector(*bone["loc"])
    t.rotation = u.Quat(bone["rot"][0], bone["rot"][1], bone["rot"][2], bone["rot"][3])
    t.scale3d = u.Vector(*bone["scale"])
    p = t.inverse().transform_location(u.Vector(pt[0], pt[1], pt[2]))
    return (p.x, p.y, p.z)


def profile_along_y(pts_cm, y_start, y_end, step=2.0, x_abs_max=6.0, z_min_filter=-12.0, z_max_filter=15.0):
    """Profile weapon underside (min Z, width X, barrel top Z) along Y (cm) in WPN_root cm space."""
    rows = []
    y = y_start
    while y <= y_end + 1e-4:
        sl = [p for p in pts_cm if abs(p[1] - y) <= step * 0.55 and abs(p[0]) <= x_abs_max and z_min_filter <= p[2] <= z_max_filter]
        if sl:
            zs = sorted(p[2] for p in sl)
            xs = [p[0] for p in sl]
            z_bot = zs[0]
            # points near bottom (within 1.5 cm of z_bot) to measure underside width and X center
            bot_pts = [p for p in sl if p[2] <= z_bot + 1.5]
            bx = [p[0] for p in bot_pts]
            rows.append({
                "y": round(y, 2),
                "n": len(sl),
                "z_min": round(z_bot, 3),
                "z_p05": round(zs[max(0, int(len(zs) * 0.05))], 3),
                "z_max": round(zs[-1], 3),
                "x_center": round(0.5 * (min(bx) + max(bx)), 3),
                "bot_w": round(max(bx) - min(bx), 3),
                "full_w": round(max(xs) - min(xs), 3),
            })
        y += step
    return rows


def main():
    report = {}

    # 1. Measure 201 bipod + legacy bipods
    for label, path in [
        ("LMG201_BipodBase", "/Game/Weapons/LMG201/Production20260927/SM_LMG201_BipodBase"),
        ("LMG201_BipodLegA", "/Game/Weapons/LMG201/Production20260927/SM_LMG201_BipodLegA"),
        ("LMG201_BipodLegB", "/Game/Weapons/LMG201/Production20260927/SM_LMG201_BipodLegB"),
        ("PKM_BipodBase_Legacy", "/Game/Weapons/PKMLowpoly20260922/Bipod26/SM_PKM_Bipod_Base"),
        ("M249_BipodBase_Legacy", "/Game/Weapons/M249/Bipod/SM_M249_Bipod_Base"),
        ("M24_BipodBase_Legacy", "/Game/Weapons/M24/Bipod20261029/SM_M24_Bipod_Base"),
        ("M24_AdvancedAction", "/Game/Weapons/M24/AdvancedAction20261029/Meshes/SM_M24_m24_advanced_action"),
    ]:
        pts, mats = get_sm_verts(path)
        entry = {"path": path, "mats": mats, "bbox": bbox(pts)}
        if label == "LMG201_BipodBase" and pts:
            # Slice Z profile of BipodBase (cm) to see clamp top vs yoke vs hinge
            zs = sorted(p[2] for p in pts)
            top_pts = [p for p in pts if p[2] >= zs[-1] - 0.5]
            entry["top_slice"] = bbox(top_pts)
            # Check center cavity (|X|<0.6) max Z vs outer ears (|X|>0.8) max Z
            mid_x = [p for p in pts if abs(p[0] - 0.08) <= 0.6]
            out_x = [p for p in pts if abs(p[0] - 0.08) > 0.8]
            entry["center_band_bbox"] = bbox(mid_x)
            entry["outer_ears_bbox"] = bbox(out_x)
        report[label] = entry
        u.log(f"SM {label}: {entry['bbox']}")

    # 2. Measure all 6 SkeletalMesh weapons in WPN_root-cm space
    sk_specs = [
        ("LMG201", "/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10", 34.0, 56.0, 100.0, False),
        ("PKM",    "/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular", 38.0, 66.0, 100.0, False),
        ("M249",   "/Game/Weapons/M249/SK_M249_V7", 30.0, 56.0, 100.0, True),
        ("SVD",    "/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock", 34.0, 66.0, 100.0, False),
        ("SVCH",   "/Game/Weapons/SVCH/Replacement20261018/RealSights20261019/SK_SVCH_RealFoldingSights", 34.0, 62.0, 100.0, True),
        ("M24",    "/Game/Weapons/M24/MotionMagazine20261027/SK_M24_MotionV9", None, None, 1.0, False),
    ]
    for name, path, y0, y1, scale_to_cm, has_5deg_roll in sk_specs:
        pts, mats, bones = get_sk_verts_and_bones(path)
        if not pts:
            u.log_warning(f"Missing SK {name}: {path}")
            report[name] = {"missing": path}
            continue
        root = bones.get("WPN_root")
        entry = {"path": path, "verts": len(pts), "mats": mats, "bones": bones}
        if root and y0 is not None:
            t = u.Transform()
            t.translation = u.Vector(*root["loc"])
            t.rotation = u.Quat(root["rot"][0], root["rot"][1], root["rot"][2], root["rot"][3])
            t.scale3d = u.Vector(*root["scale"])
            inv = t.inverse()
            local_cm = []
            for p in pts:
                q = inv.transform_location(u.Vector(p[0], p[1], p[2]))
                local_cm.append((q.x * scale_to_cm, q.y * scale_to_cm, q.z * scale_to_cm))
            entry["wpn_root_cm_bbox"] = bbox(local_cm)
            entry["profile_wpn_cm"] = profile_along_y(local_cm, y0, y1, step=2.0)
            if has_5deg_roll:
                ang = math.atan2(-0.087155794, 0.996194694)
                ca, sa = math.cos(ang), math.sin(ang)
                upright = [(x * ca - z * sa, y, x * sa + z * ca) for (x, y, z) in local_cm]
                entry["profile_upright_cm"] = profile_along_y(upright, y0, y1, step=2.0)
        elif name == "M24" and root:
            # Map SK_M24_MotionV9 into exact M24Attachments::Mount attachment-cm frame (-Y forward, +Z up)!
            rear = u.Vector(*bones["WPN_RearSight"]["loc"])
            front = u.Vector(*bones["WPN_FrontSight"]["loc"])
            mag = u.Vector(*bones["WPN_SOCKET_Magazine"]["loc"])
            s_rear = u.Vector(-0.0254083425, 0.1819224795, 17.7973091602)
            s_front = u.Vector(-0.0254083425, -41.1078542471, 17.7973091602)
            s_mag = u.Vector(0.0000016143, -18.4658959508, 5.5959127843)
            def make_from_xz(x_axis, z_axis):
                x = x_axis.normal()
                y = z_axis.cross(x).normal()
                z = x.cross(y).normal()
                return x, y, z
            sx, sy, sz = make_from_xz(s_front - s_rear, s_rear - s_mag)
            tx, ty, tz = make_from_xz(front - rear, rear - mag)
            scale = (front - rear).length() / (s_front - s_rear).length()
            # Map component point p -> M24 attachment-cm point q:
            # p - rear = scale * R * (q - s_rear)  =>  q = s_rear + (1/scale) * R^T * (p - rear)
            att_pts = []
            inv_s = 1.0 / scale
            for p in pts:
                dp = u.Vector(p[0], p[1], p[2]) - rear
                a, b, c = dp.dot(tx) * inv_s, dp.dot(ty) * inv_s, dp.dot(tz) * inv_s
                q = s_rear + sx * a + sy * b + sz * c
                att_pts.append((q.x, q.y, q.z))
            entry["m24_attach_scale"] = round(scale, 6)
            entry["m24_attach_cm_bbox"] = bbox(att_pts)
            # In M24 attachment cm, -Y is forward! Profile from y = -60 to -30 (pass -y as positive forward!)
            att_fwd = [(-p[0], -p[1], p[2]) for p in att_pts]
            entry["m24_factory_profile_negY_cm"] = profile_along_y(att_fwd, 32.0, 60.0, step=2.0, x_abs_max=6.0, z_min_filter=-5.0, z_max_filter=22.0)
            # Also profile SM_M24_m24_advanced_action in same (-X, -Y, Z) forward frame!
            adv_pts, _ = get_sm_verts("/Game/Weapons/M24/AdvancedAction20261029/Meshes/SM_M24_m24_advanced_action")
            if adv_pts:
                adv_fwd = [(-p[0], -p[1], p[2]) for p in adv_pts]
                entry["m24_advanced_profile_negY_cm"] = profile_along_y(adv_fwd, 32.0, 60.0, step=2.0, x_abs_max=6.0, z_min_filter=-5.0, z_max_filter=22.0)
        report[name] = entry
        u.log(f"SK {name}: verts={len(pts)} bones={list(bones.keys())}")

    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"SAVED_MEASUREMENTS: {OUT}")


if __name__ == "__main__":
    main()
