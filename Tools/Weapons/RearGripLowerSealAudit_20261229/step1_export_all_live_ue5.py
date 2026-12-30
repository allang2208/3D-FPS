r"""Step 1 (UE 5.8 -NullRHI, read-only export via V3.5 queue):
Exports ALL live UE 5.8 assets participating in the 11-platform UGR-2 Rear Grip Standardization:
  - 22 standardized long-gun SkeletalMeshes (M4A1 x3, HK416 x3, M16A2 x3, QBZ-191 x3, AKM x3, A762 x3,
    M249, PKM, LMG-201, Saiga 12K) + SK_M24_MotionV9 (read-only reference)
  - 3 AKM Legendary Exterior StaticMeshes (FireLance Exterior, FireLance OpticClear, AEGIS BlackFalcon)
  - 6 M24 Chassis StaticMeshes (AdvancedFront, Skeleton Adv/Native, CarbonSpine Adv/Native, AdvFull ref)
  - 7 Rear Grip StaticMeshes (all 6 SM_UGR2_* + SM_M24_PistolGrip_Default)
Records exact live metadata (material slots, morphs, bones, LODs, sockets, SHA-256) into
D:\FPS3D\FPSGAME\Work\RearGripLowerSealAudit_20261229\live_manifest.json.
"""
import hashlib, json, sys
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
sys.path.insert(0, str(ROOT / "Tools/Build"))
from ue_python_queue import require_ue_ticket

require_ue_ticket(__file__, writes=False)

CONTENT  = ROOT / "Content"
WORK_DIR = ROOT / r"Work\RearGripLowerSealAudit_20261229"
EXP_SK   = WORK_DIR / "ExportedSK"
EXP_SM   = WORK_DIR / "ExportedSM"
EXP_GR   = WORK_DIR / "ExportedGrips"
for d in (WORK_DIR, EXP_SK, EXP_SM, EXP_GR):
    d.mkdir(parents=True, exist_ok=True)

SK_ASSETS = {
    # M4A1 (3)
    "m4a1_factory":       "/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416",
    "m4a1_frost":         "/Game/Weapons/M4/FrostArcane_20261213/SK_M4_FrostArcane_HK416",
    "m4a1_energy":        "/Game/Weapons/M4/EnergyAccelerator_20261213/SK_M4_EnergyAccelerator_HK416",
    # HK416 (3)
    "hk416_factory":      "/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny",
    "hk416_silenthunter": "/Game/Weapons/HK416/SilentHunter_20261214/SK_HK416_SilentHunter_Manny",
    "hk416_hydraulic":    "/Game/Weapons/HK416/HeavyHydraulic_20261214/SK_HK416_HeavyHydraulic_Manny",
    # M16A2 (3)
    "m16a2_factory":      "/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny",
    "m16a2_dawn":         "/Game/Weapons/M16A2/DawnVerdict_20261214/SK_M16_DawnVerdict_Manny",
    "m16a2_astral":       "/Game/Weapons/M16A2/AstralOrrery_20261215/SK_M16_AstralOrrery_Manny",
    # QBZ-191 (3)
    "qbz191_factory":     "/Game/Weapons/QBZ191/RearGrip20260913/SK_QBZ191_Manny",
    "qbz191_obsidian":    "/Game/Weapons/QBZ191/Obsidian20261216/SK_QBZ191_Obsidian_Manny",
    "qbz191_argent":      "/Game/Weapons/QBZ191/Argent20261217/SK_QBZ191_Argent_Manny",
    # AKM (3)
    "akm_factory":        "/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative",
    "akm_aegis":          "/Game/Weapons/AKMBlackFalcon/R2/SK_AKM_BlackFalcon_FactoryIrons",
    "akm_firelance":      "/Game/Weapons/AKMIronSturgeon/R25/SK_AKM_FireLance_Base",
    # A762 (3)
    "a762_factory":       "/Game/Weapons/A762/Integrated20260920/SK_A762_Manny",
    "a762_emrail":        "/Game/Weapons/A762/V2_20261209/EMRail/SK_A762_EMRail_Manny",
    "a762_amethyst":      "/Game/Weapons/A762/V2_20261209/Amethyst/SK_A762_Amethyst_Manny",
    # Phase-2 Non-Rifles (4)
    "m249":               "/Game/Weapons/M249/SK_M249_V7",
    "pkm":                "/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular",
    "lmg201":             "/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10",
    "saiga12k":           "/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny",
    # M24 read-only reference
    "m24_sk_ro":          "/Game/Weapons/M24/MotionMagazine20261027/SK_M24_MotionV9",
}

SM_ASSETS = {
    # AKM Legendary Exteriors
    "akm_firelance_ext":   "/Game/Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior",
    "akm_firelance_optic": "/Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_OpticClear",
    "akm_aegis_ext":       "/Game/Weapons/AKMBlackFalcon/R3/SM_AKM_BlackFalcon_Exterior",
    # M24 Chassis & Stocks
    "m24_adv_front":       "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_AdvancedFront_ForIndependentGrip",
    "m24_skel_adv":        "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_ReceiverStock_Advanced",
    "m24_carbon_adv":      "/Game/Weapons/M24/CarbonSpine20261104/Meshes/SM_M24_CarbonSpine_Advanced",
    "m24_skel_native":     "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_ReceiverStock_Native",
    "m24_carbon_native":   "/Game/Weapons/M24/CarbonSpine20261104/Meshes/SM_M24_CarbonSpine_Native",
    "m24_adv_full":        "/Game/Weapons/M24/AdvancedAction20261029/Meshes/SM_M24_m24_advanced_action",
}

GRIP_ASSETS = {
    "phantom":             "/Game/Weapons/RearGripUGR2/Grips/SM_UGR2_PhantomSL",
    "stable":              "/Game/Weapons/RearGripUGR2/Grips/SM_UGR2_StableAntiSlip",
    "balanced":            "/Game/Weapons/RearGripUGR2/Grips/SM_UGR2_Balanced",
    "hk416_tactical":      "/Game/Weapons/RearGripUGR2/Grips/SM_UGR2_HK416Tactical",
    "qbz_obsidian":        "/Game/Weapons/RearGripUGR2/Grips/SM_UGR2_QBZ191_Obsidian",
    "qbz_argent":          "/Game/Weapons/RearGripUGR2/Grips/SM_UGR2_QBZ191_Argent",
    "m24_default":         "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_PistolGrip_Default",
}


def ue_to_disk(ue_path: str) -> Path:
    assert ue_path.startswith("/Game/")
    return CONTENT / (ue_path[len("/Game/"):].replace("/", "\\") + ".uasset")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def export_fbx(asset, out_path: Path):
    task = u.AssetExportTask()
    task.set_editor_property("object", asset)
    task.set_editor_property("filename", str(out_path))
    task.set_editor_property("automated", True)
    task.set_editor_property("prompt", False)
    task.set_editor_property("replace_identical", True)
    opts = u.FbxExportOption()
    opts.set_editor_property("ascii", False)
    opts.set_editor_property("collision", False)
    opts.set_editor_property("level_of_detail", False)
    opts.set_editor_property("vertex_color", False)
    opts.set_editor_property("export_morph_targets", True)
    opts.set_editor_property("force_front_x_axis", False)
    task.set_editor_property("options", opts)
    ok = bool(u.Exporter.run_asset_export_task(task))
    assert ok and out_path.exists() and out_path.stat().st_size > 256, f"FBX export failed: {out_path}"


def xf_dict(xf: u.Transform) -> dict:
    t = xf.translation; q = xf.rotation; s = xf.scale3d
    return {
        "t": [round(float(t.x), 5), round(float(t.y), 5), round(float(t.z), 5)],
        "q": [round(float(q.x), 6), round(float(q.y), 6), round(float(q.z), 6), round(float(q.w), 6)],
        "s": [round(float(s.x), 5), round(float(s.y), 5), round(float(s.z), 5)],
    }


sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)

manifest = {"skeletal": {}, "static": {}, "grips": {}}

for key, ue_path in SK_ASSETS.items():
    sk = u.load_asset(ue_path)
    assert sk is not None, f"Failed to load SK {ue_path}"
    dp = ue_to_disk(ue_path)
    fbx_p = EXP_SK / f"{key}.fbx"
    export_fbx(sk, fbx_p)

    act = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    comp = act.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk)
    nb = int(comp.get_num_bones())
    bones = {}
    for bn in ("WPN_root", "WPN_Trigger", "PKM_Trigger", "WPN_SOCKET_Magazine", "WPN_Magazine"):
        if comp.get_bone_index(u.Name(bn)) >= 0:
            bones[bn] = xf_dict(comp.get_socket_transform(u.Name(bn), u.RelativeTransformSpace.RTS_COMPONENT))
    root_bone = str(comp.get_bone_name(0)) if nb > 0 else ""
    actor_sub.destroy_actor(act)

    mats = [
        {"idx": i, "slot": str(m.material_slot_name), "mat": m.material_interface.get_path_name() if m.material_interface else None}
        for i, m in enumerate(sk.materials)
    ]
    skel = sk.get_editor_property("skeleton")
    lod_s = sk.get_editor_property("lod_settings")
    phys = sk.get_editor_property("physics_asset")
    pp_abp = sk.get_editor_property("post_process_anim_blueprint")
    morphs = [str(n) for n in sk.get_all_morph_target_names()]
    manifest["skeletal"][key] = {
        "ue_path": ue_path,
        "disk_path": str(dp),
        "sha256": sha256_file(dp),
        "fbx_path": str(fbx_p),
        "skeleton": skel.get_path_name() if skel else None,
        "root_bone": root_bone,
        "num_bones": nb,
        "num_lods": int(sk_sub.get_lod_count(sk)),
        "num_morphs": len(morphs),
        "lod_settings": lod_s.get_path_name() if lod_s else None,
        "physics_asset": phys.get_path_name() if phys else None,
        "post_process_abp": pp_abp.get_path_name() if pp_abp else None,
        "materials": mats,
        "bones": bones,
    }
    u.log(f"EXP_SK {key:20s} bones={nb:3d} morphs={len(morphs):2d} lods={manifest['skeletal'][key]['num_lods']} mats={len(mats):2d}")


def dump_sm_group(src_map: dict, out_dir: Path, dst_dict: dict, tag: str):
    for key, ue_path in src_map.items():
        sm = u.load_asset(ue_path)
        assert sm is not None, f"Failed to load SM {ue_path}"
        dp = ue_to_disk(ue_path)
        fbx_p = out_dir / f"{key}.fbx"
        export_fbx(sm, fbx_p)
        bb = sm.get_bounding_box()
        mats = [
            {"idx": i, "slot": str(m.material_slot_name), "mat": m.material_interface.get_path_name() if m.material_interface else None}
            for i, m in enumerate(sm.static_materials)
        ]
        sockets = []
        try:
            sock_arr = sm.get_editor_property("sockets") or []
            for sock in sock_arr:
                if sock:
                    loc = sock.get_editor_property("relative_location")
                    rot = sock.get_editor_property("relative_rotation")
                    scl = sock.get_editor_property("relative_scale")
                    sockets.append({
                        "name": str(sock.get_editor_property("socket_name")),
                        "loc": [round(float(loc.x), 5), round(float(loc.y), 5), round(float(loc.z), 5)],
                        "rot": [round(float(rot.pitch), 5), round(float(rot.yaw), 5), round(float(rot.roll), 5)],
                        "scl": [round(float(scl.x), 5), round(float(scl.y), 5), round(float(scl.z), 5)],
                    })
        except Exception:
            pass
        dst_dict[key] = {
            "ue_path": ue_path,
            "disk_path": str(dp),
            "sha256": sha256_file(dp),
            "fbx_path": str(fbx_p),
            "tris0": int(sm.get_num_triangles(0)),
            "lods": int(sm.get_num_lods()),
            "bbox_min": [round(float(bb.min.x), 4), round(float(bb.min.y), 4), round(float(bb.min.z), 4)],
            "bbox_max": [round(float(bb.max.x), 4), round(float(bb.max.y), 4), round(float(bb.max.z), 4)],
            "materials": mats,
            "sockets": sockets,
        }
        u.log(f"EXP_{tag} {key:22s} tris0={dst_dict[key]['tris0']:6d} lods={dst_dict[key]['lods']} mats={len(mats)} socks={len(sockets)}")


dump_sm_group(SM_ASSETS, EXP_SM, manifest["static"], "SM")
dump_sm_group(GRIP_ASSETS, EXP_GR, manifest["grips"], "GR")

out_json = WORK_DIR / "live_manifest.json"
out_json.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
u.log(f"STEP1_EXPORT_ALL_LIVE_DONE -> {out_json}")
