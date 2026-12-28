"""Step 0 — Inspect Desert Eagle 3D Anatomy (SK_DE50_Manny, Dual_DE50_r/l, SM_DE50_*) & Shared 4K Pistol Attachments."""
import json, struct
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleGunsmith_20261227\RefTruth")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def _pick(res, cls):
    if isinstance(res, tuple):
        for x in res:
            if isinstance(x, cls):
                return x
    return res


def inspect_sk(path: str, tag: str, export_bin: bool = False):
    sk = u.load_asset(path)
    if not sk:
        return {"error": f"missing {path}"}
    # Bones & ref pose via Skeleton / SkeletalMesh
    skel = sk.skeleton
    info = {
        "path": path,
        "skeleton": skel.get_path_name() if skel else None,
        "slots": [f"{i}:{m.material_slot_name}:{(m.material_interface.get_path_name() if m.material_interface else 'None')}" for i, m in enumerate(sk.materials)],
        "sockets": [],
        "bones": [],
    }
    for i in range(sk.num_sockets()):
        sock = sk.get_socket_by_index(i)
        info["sockets"].append({
            "name": str(sock.socket_name),
            "bone": str(sock.bone_name),
            "loc": [round(float(sock.relative_location.x), 4), round(float(sock.relative_location.y), 4), round(float(sock.relative_location.z), 4)],
            "rot": [round(float(sock.relative_rotation.pitch), 3), round(float(sock.relative_rotation.yaw), 3), round(float(sock.relative_rotation.roll), 3)],
        })

    # Spawn transient SkeletalMeshActor to read exact component-space bone transforms in RefPose!
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    a = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(), transient=True)
    comp = a.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk)
    bone_names = [str(comp.get_bone_name(i)) for i in range(comp.get_num_bones())]
    wpn_bones = {}
    for bn in bone_names:
        low = bn.lower()
        if any(k in low for k in ("wpn", "slide", "barrel", "mag", "muzzle", "sight", "trigger", "hammer", "catch", "grip", "rail", "de50", "gun", "root")):
            tf = comp.get_socket_transform(bn, u.RelativeTransformSpace.RTS_COMPONENT)
            l = tf.translation
            r = tf.rotation.rotator()
            # Also local axes in component space
            fx = tf.rotation.get_axis_x()
            fy = tf.rotation.get_axis_y()
            fz = tf.rotation.get_axis_z()
            wpn_bones[bn] = {
                "parent": str(comp.get_parent_bone(bn)),
                "loc_cm": [round(float(l.x), 4), round(float(l.y), 4), round(float(l.z), 4)],
                "rot_deg": [round(float(r.pitch), 3), round(float(r.yaw), 3), round(float(r.roll), 3)],
                "ax_x": [round(float(fx.x), 5), round(float(fx.y), 5), round(float(fx.z), 5)],
                "ax_y": [round(float(fy.x), 5), round(float(fy.y), 5), round(float(fy.z), 5)],
                "ax_z": [round(float(fz.x), 5), round(float(fz.y), 5), round(float(fz.z), 5)],
            }
    info["wpn_bones"] = wpn_bones
    info["num_bones"] = len(bone_names)

    # Check Fire & Reload anim tracks via AnimationLibrary to see WHICH bones move relative to WPN_root!
    if tag == "single":
        fire_anim = u.load_asset("/Game/Weapons/DesertEagle/R12/Single/Animations/A_DE50_fire")
        if fire_anim:
            num_f = int(u.AnimationLibrary.get_num_frames(fire_anim))
            info["fire_num_frames"] = num_f
            f0, f_peak = {}, {}
            for bn in wpn_bones:
                try:
                    t0 = u.AnimationLibrary.get_bone_pose_for_frame(fire_anim, bn, 0, False)
                    t1 = u.AnimationLibrary.get_bone_pose_for_frame(fire_anim, bn, min(5, num_f - 1), False)
                    f0[bn] = [round(float(t0.translation.x), 4), round(float(t0.translation.y), 4), round(float(t0.translation.z), 4)]
                    f_peak[bn] = [round(float(t1.translation.x), 4), round(float(t1.translation.y), 4), round(float(t1.translation.z), 4)]
                except Exception:
                    pass
            info["fire_local_f0"] = f0
            info["fire_local_f5"] = f_peak

    a.destroy_actor()

    if export_bin:
        dm = u.DynamicMesh()
        u.GeometryScript_Materials.enable_material_i_ds(dm)
        u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(
            sk, dm,
            u.GeometryScriptCopyMeshFromAssetOptions(),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA, lod_index=0),
        )
        v_list = _pick(u.GeometryScript_MeshQueries.get_all_vertex_positions(dm, False), u.GeometryScriptVectorList)
        verts = u.GeometryScript_List.convert_vector_list_to_array(v_list)
        t_list = _pick(u.GeometryScript_MeshQueries.get_all_triangle_indices(dm, False), u.GeometryScriptTriangleList)
        tris = u.GeometryScript_List.convert_triangle_list_to_array(t_list)
        mid_list = _pick(u.GeometryScript_Materials.get_all_triangle_material_i_ds(dm), u.GeometryScriptIndexList)
        mat_ids = [int(x) for x in u.GeometryScript_List.convert_index_list_to_array(mid_list)]
        counts = {}
        bad_ids = set()
        for i, m in enumerate(sk.materials):
            sn = str(m.material_slot_name).lower()
            mn = (m.material_interface.get_name() if m.material_interface else "").lower()
            if any(k in sn or k in mn for k in ("manny", "skin", "bareskin", "arm", "hand", "reserve")):
                bad_ids.add(i)
        kept_t, kept_m = [], []
        for t, m in zip(tris, mat_ids):
            counts[str(m)] = counts.get(str(m), 0) + 1
            if m not in bad_ids:
                kept_t.append((int(t.x), int(t.y), int(t.z)))
                kept_m.append(m)
        used = sorted({vi for t in kept_t for vi in t})
        remap = {o: n for n, o in enumerate(used)}
        out_p = OUT_DIR / f"host_de50_{tag}.bin"
        with out_p.open("wb") as f:
            f.write(struct.pack("<II", len(used), len(kept_t)))
            bv = bytearray(len(used) * 12)
            for ni, oi in enumerate(used):
                v = verts[oi]
                struct.pack_into("<fff", bv, ni * 12, float(v.x), float(v.y), float(v.z))
            f.write(bv)
            bt = bytearray(len(kept_t) * 12)
            for ti, (aa, bb, cc) in enumerate(kept_t):
                struct.pack_into("<III", bt, ti * 12, remap[aa], remap[bb], remap[cc])
            f.write(bt)
            bm = bytearray(len(kept_m) * 4)
            for ti, m in enumerate(kept_m):
                struct.pack_into("<i", bm, ti * 4, m)
            f.write(bm)
        info["mat_counts"] = counts
        info["stripped_ids"] = sorted(bad_ids)
        info["kept_tris"] = len(kept_t)
    return info


def inspect_sm(path: str):
    sm = u.load_asset(path)
    if not sm:
        return {"error": f"missing {path}"}
    bb = sm.get_bounding_box()
    socks = []
    for sname in ("Muzzle", "AimGuide", "Emitter", "SightRear", "SightFront", "SightUp", "AimCenter", "MountRear", "MountFace", "MagazineExit", "OpticSeat"):
        s = sm.find_socket(sname)
        if s:
            socks.append({
                "name": str(s.socket_name),
                "loc": [round(float(s.relative_location.x), 4), round(float(s.relative_location.y), 4), round(float(s.relative_location.z), 4)],
                "rot": [round(float(s.relative_rotation.pitch), 3), round(float(s.relative_rotation.yaw), 3), round(float(s.relative_rotation.roll), 3)],
            })
    return {
        "path": path,
        "lods": [int(sm.get_num_triangles(i)) for i in range(sm.get_num_lods())],
        "bbox_min_cm": [round(float(bb.min.x), 4), round(float(bb.min.y), 4), round(float(bb.min.z), 4)],
        "bbox_max_cm": [round(float(bb.max.x), 4), round(float(bb.max.y), 4), round(float(bb.max.z), 4)],
        "slots": [f"{i}:{m.material_slot_name}:{(m.material_interface.get_path_name() if m.material_interface else 'None')}" for i, m in enumerate(sm.static_materials)],
        "sockets": socks,
    }


rep = {"skeletal": {}, "static": {}}
rep["skeletal"]["single"] = inspect_sk("/Game/Weapons/DesertEagle/R13/Single/SK_DE50_Manny", "single", export_bin=True)
rep["skeletal"]["dual_r"] = inspect_sk("/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/r/SK_Dual_DE50_r", "dual_r", export_bin=False)
rep["skeletal"]["dual_l"] = inspect_sk("/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/l/SK_Dual_DE50_l", "dual_l", export_bin=False)
rep["skeletal"]["r3_dual_r"] = inspect_sk("/Game/Weapons/PistolFamily/R3/DesertEagle/r/SK_Dual_DE50_r", "r3_dual_r", export_bin=False)
rep["skeletal"]["r3_dual_l"] = inspect_sk("/Game/Weapons/PistolFamily/R3/DesertEagle/l/SK_Dual_DE50_l", "r3_dual_l", export_bin=False)

REF_SMS = {
    "de50_body":        "/Game/Weapons/DesertEagle/R12/Assembly/SM_DE50_body",
    "de50_slide":       "/Game/Weapons/DesertEagle/R12/Assembly/SM_DE50_slide",
    "de50_mag":         "/Game/Weapons/DesertEagle/R12/Assembly/SM_DE50_magazine",
    "de50_dropmag":     "/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_desert_eagle",
    "pv_holo":          "/Game/Weapons/Holographic_20261223/Meshes/SM_HX10_PitViper2011",
    "pv_pano":          "/Game/Weapons/PanoramicRedDot_20261220/Meshes/SM_RD01_PitViper2011",
    "m1911_holo":       "/Game/Weapons/Holographic_20261223/Meshes/SM_HX10_M1911",
    "m1911_pano":       "/Game/Weapons/PanoramicRedDot_20261220/Meshes/SM_RD01_M1911",
    "dw_holo":          "/Game/Weapons/Holographic_20261223/Meshes/SM_HX10_DanWesson715",
    "dw_pano":          "/Game/Weapons/PanoramicRedDot_20261220/Meshes/SM_RD01_DanWesson715",
    "pic_holo":         "/Game/Weapons/Holographic_20261223/Meshes/SM_HX10_Picatinny",
    "pic_pano":         "/Game/Weapons/PanoramicRedDot_20261220/Meshes/SM_RD01_Picatinny",
    "pv_nt4s":          "/Game/Weapons/Suppressors_20261220/Meshes/SM_NT4S_PitViper2011",
    "pv_kestrel":       "/Game/Weapons/Suppressors_20261220/Meshes/SM_KESTREL9K_PitViper2011",
    "pv_vex30m":        "/Game/Weapons/Suppressors_20261220/Meshes/SM_VEX30M_PitViper2011",
    "pv_m73b":          "/Game/Weapons/MuzzleBrakes_20261220/Meshes/SM_M73B_PitViper2011",
    "pv_krs42":         "/Game/Weapons/MuzzleBrakes_20261220/Meshes/SM_KRS42_PitViper2011",
    "pv_multical":      "/Game/Weapons/PitViper2011/Attachments20261002/SM_PitViper2011_multi_caliber_suppressor",
    "common_multical":  "/Game/Weapons/CommonHK41620260930/Meshes/SM_Common_multi_caliber_suppressor",
    "pistol_multical":  "/Game/Weapons/CommonHK41620260930/Meshes/SM_Pistol_multi_caliber_suppressor",
    "rifle_nt4s":       "/Game/Weapons/Suppressors_20261220/Meshes/SM_NT4S_Rifle",
    "rifle_kestrel":    "/Game/Weapons/Suppressors_20261220/Meshes/SM_KESTREL9K_Rifle",
    "rifle_vex30m":     "/Game/Weapons/Suppressors_20261220/Meshes/SM_VEX30M_Rifle",
    "rifle_m73b":       "/Game/Weapons/MuzzleBrakes_20261220/Meshes/SM_M73B_Rifle",
    "rifle_krs42":      "/Game/Weapons/MuzzleBrakes_20261220/Meshes/SM_KRS42_Rifle",
    "rl01_pv":          "/Game/Weapons/TacticalDevices20260913/RL01_R4/Meshes/SM_RL01_PIT_VIPER2011_1",
    "fl01_pv":          "/Game/Weapons/TacticalDevices20260913/FL01_R3/Meshes/SM_FL01_PIT_VIPER2011_1",
    "bl01_pv":          "/Game/Weapons/TacticalDevices20260913/BL01_R3/Meshes/SM_BL01_PIT_VIPER2011_1",
    "rl01_m1911":       "/Game/Weapons/TacticalDevices20260913/RL01_R4/Meshes/SM_RL01_M1911_1",
    "pv_ext_mag":       "/Game/Weapons/PitViper2011/Attachments20261002/SM_PitViper2011_ext_mag",
    "m1911_ext_mag":    "/Game/Weapons/PistolFamily/R3/M1911/SM_M1911_Ext",
}
for k, p in REF_SMS.items():
    rep["static"][k] = inspect_sm(p)

out_json = OUT_DIR / "de50_anatomy_and_refs.json"
out_json.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
u.log(f"DE50_ANATOMY_WRITTEN -> {out_json}")
