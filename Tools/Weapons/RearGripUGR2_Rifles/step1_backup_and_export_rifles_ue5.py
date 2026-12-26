r"""Step 1 (Full Rifle Rollout):
1. Immutable SHA-256 disk backup of ALL 18 rifle SkeletalMeshes + 2 AKM exteriors + 5 source rear-grip StaticMeshes
   to F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\RearGripUnifiedStandard_20261225\Backup_Rifles_20261225\.
2. Export all 18 rifle SkeletalMeshes (with MorphTargets & full skeleton, under -AllowCommandletRendering -d3d12)
   + 2 AKM exteriors + 5 rear-grip StaticMeshes to D:\FPS3D\FPSGAME\Work\RearGripUGR2_Rifles\.
3. Save full exact metadata manifest (MorphTargets, Bones, Material slots, LOD settings, WPN_root scale/pose).
"""
import hashlib, json, shutil
from pathlib import Path
import unreal as u

WORK_DIR   = Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_Rifles")
FBX_SK_DIR = WORK_DIR / "ExportedRiflesFBX"
FBX_GR_DIR = WORK_DIR / "ExportedGripsFBX"
FBX_EX_DIR = WORK_DIR / "ExportedExteriorsFBX"
BACKUP_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\RearGripUnifiedStandard_20261225\Backup_Rifles_20261225")
CONTENT_ROOT = Path(r"D:\FPS3D\FPSGAME\Content")

for d in (WORK_DIR, FBX_SK_DIR, FBX_GR_DIR, FBX_EX_DIR, BACKUP_DIR):
    d.mkdir(parents=True, exist_ok=True)

RIFLES = [
    # M4A1 (3)
    ("m4a1_factory",       "/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416"),
    ("m4a1_frost",         "/Game/Weapons/M4/FrostArcane_20261213/SK_M4_FrostArcane_HK416"),
    ("m4a1_energy",        "/Game/Weapons/M4/EnergyAccelerator_20261213/SK_M4_EnergyAccelerator_HK416"),
    # HK416 (3)
    ("hk416_factory",      "/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny"),
    ("hk416_silenthunter", "/Game/Weapons/HK416/SilentHunter_20261214/SK_HK416_SilentHunter_Manny"),
    ("hk416_hydraulic",    "/Game/Weapons/HK416/HeavyHydraulic_20261214/SK_HK416_HeavyHydraulic_Manny"),
    # M16A2 (3)
    ("m16a2_factory",      "/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny"),
    ("m16a2_dawn",         "/Game/Weapons/M16A2/DawnVerdict_20261214/SK_M16_DawnVerdict_Manny"),
    ("m16a2_astral",       "/Game/Weapons/M16A2/AstralOrrery_20261215/SK_M16_AstralOrrery_Manny"),
    # QBZ-191 (3)
    ("qbz191_factory",     "/Game/Weapons/QBZ191/RearGrip20260913/SK_QBZ191_Manny"),
    ("qbz191_obsidian",    "/Game/Weapons/QBZ191/Obsidian20261216/SK_QBZ191_Obsidian_Manny"),
    ("qbz191_argent",      "/Game/Weapons/QBZ191/Argent20261217/SK_QBZ191_Argent_Manny"),
    # AKM (3)
    ("akm_factory",        "/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative"),
    ("akm_aegis",          "/Game/Weapons/AKMBlackFalcon/R2/SK_AKM_BlackFalcon_FactoryIrons"),
    ("akm_firelance",      "/Game/Weapons/AKMIronSturgeon/R25/SK_AKM_FireLance_Base"),
    # A762 (3)
    ("a762_factory",       "/Game/Weapons/A762/Integrated20260920/SK_A762_Manny"),
    ("a762_emrail",        "/Game/Weapons/A762/V2_20261209/EMRail/SK_A762_EMRail_Manny"),
    ("a762_amethyst",      "/Game/Weapons/A762/V2_20261209/Amethyst/SK_A762_Amethyst_Manny"),
]

SOURCE_GRIPS = [
    ("stable",         "/Game/Weapons/StableRearGripV2_20261214/M4/SM_M4_StableAntiSlipRearGrip"),
    ("balanced",       "/Game/Weapons/RearGripFinish20260913/M4/balanced/Seam20260914/SM_BalancedRearGrip"),
    ("hk416_tactical", "/Game/Weapons/HK416/ARParts20261001/M4/SM_416_RearGrip"),
    ("qbz_obsidian",   "/Game/Weapons/QBZ191/Obsidian20261216/SM_QBZ191_OBS_Grip"),
    ("qbz_argent",     "/Game/Weapons/QBZ191/Argent20261217/SM_QBZ191_ARG_Grip"),
]

EXTERIORS = [
    ("akm_aegis_ext",     "/Game/Weapons/AKMBlackFalcon/R3/SM_AKM_BlackFalcon_Exterior"),
    ("akm_firelance_ext", "/Game/Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior"),
]

def ue_to_disk(ue_path: str) -> Path:
    assert ue_path.startswith("/Game/")
    return CONTENT_ROOT / (ue_path[6:] + ".uasset")

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def backup_uasset(key: str, ue_path: str) -> dict:
    src = ue_to_disk(ue_path)
    assert src.exists(), f"Missing uasset on disk: {src}"
    dst = BACKUP_DIR / f"{key}__{src.name}"
    if not dst.exists():
        shutil.copy2(src, dst)
    return {"disk_path": str(src), "backup_path": str(dst), "sha256": sha256_file(dst)}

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
    ok = u.Exporter.run_asset_export_task(task)
    assert ok and out_path.exists() and out_path.stat().st_size > 1024, f"Export failed: {out_path}"

def xform_dict(t):
    q = t.rotation
    return {
        "t": [round(float(t.translation.x), 4), round(float(t.translation.y), 4), round(float(t.translation.z), 4)],
        "q": [round(float(q.x), 6), round(float(q.y), 6), round(float(q.z), 6), round(float(q.w), 6)],
        "s": [round(float(t.scale3d.x), 4), round(float(t.scale3d.y), 4), round(float(t.scale3d.z), 4)],
    }

actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
manifest = {"rifles": {}, "grips": {}, "exteriors": {}}

for key, ue_path in RIFLES:
    bk = backup_uasset(key, ue_path)
    sk = u.load_asset(ue_path)
    assert sk is not None, f"Failed to load {ue_path}"
    act = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0,0,0), u.Rotator(0,0,0))
    c = act.skeletal_mesh_component; c.set_skeletal_mesh_asset(sk)
    num_bones = c.get_num_bones()
    wpn_root_t = xform_dict(c.get_socket_transform(u.Name("WPN_root"), u.RelativeTransformSpace.RTS_COMPONENT))
    wpn_trig_t = xform_dict(c.get_socket_transform(u.Name("WPN_Trigger"), u.RelativeTransformSpace.RTS_COMPONENT)) if c.get_bone_index(u.Name("WPN_Trigger")) >= 0 else None
    wpn_mag_t  = xform_dict(c.get_socket_transform(u.Name("WPN_SOCKET_Magazine"), u.RelativeTransformSpace.RTS_COMPONENT)) if c.get_bone_index(u.Name("WPN_SOCKET_Magazine")) >= 0 else None
    actor_sub.destroy_actor(act)

    mats = []
    for idx, m in enumerate(sk.materials):
        mats.append({
            "idx": idx,
            "slot": str(m.material_slot_name),
            "mat": m.material_interface.get_path_name() if m.material_interface else None,
        })
    morphs = [str(n) for n in sk.get_all_morph_target_names()]
    lod_settings = sk.get_editor_property("lod_settings")
    fbx_path = FBX_SK_DIR / f"{key}.fbx"
    export_fbx(sk, fbx_path)
    manifest["rifles"][key] = {
        "ue_path": ue_path,
        **bk,
        "skeleton": sk.skeleton.get_path_name() if sk.skeleton else None,
        "num_bones": int(num_bones),
        "num_morphs": len(morphs),
        "lod_settings": lod_settings.get_path_name() if lod_settings else None,
        "materials": mats,
        "wpn_root_comp": wpn_root_t,
        "wpn_trigger_comp": wpn_trig_t,
        "wpn_mag_comp": wpn_mag_t,
        "fbx_path": str(fbx_path),
        "fbx_bytes": fbx_path.stat().st_size,
    }
    u.log(f"EXPORTED_RIFLE {key:20s} bones={num_bones:3d} morphs={len(morphs):2d} mats={len(mats):2d} wpn_s={wpn_root_t['s'][0]:.1f} bytes={fbx_path.stat().st_size}")

for key, ue_path in SOURCE_GRIPS:
    bk = backup_uasset(f"grip_{key}", ue_path)
    sm = u.load_asset(ue_path)
    assert sm is not None, f"Failed to load grip {ue_path}"
    fbx_path = FBX_GR_DIR / f"{key}.fbx"
    export_fbx(sm, fbx_path)
    mats = [{"idx": i, "slot": str(m.material_slot_name), "mat": m.material_interface.get_path_name() if m.material_interface else None}
            for i, m in enumerate(sm.static_materials)]
    manifest["grips"][key] = {"ue_path": ue_path, **bk, "materials": mats, "fbx_path": str(fbx_path)}
    u.log(f"EXPORTED_GRIP  {key:20s} mats={len(mats)} bytes={fbx_path.stat().st_size}")

for key, ue_path in EXTERIORS:
    bk = backup_uasset(f"ext_{key}", ue_path)
    sm = u.load_asset(ue_path)
    assert sm is not None, f"Failed to load exterior {ue_path}"
    fbx_path = FBX_EX_DIR / f"{key}.fbx"
    export_fbx(sm, fbx_path)
    manifest["exteriors"][key] = {"ue_path": ue_path, **bk, "fbx_path": str(fbx_path)}
    u.log(f"EXPORTED_EXT   {key:20s} bytes={fbx_path.stat().st_size}")

(WORK_DIR / "rifles_export_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
(BACKUP_DIR / "rifles_backup_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("STEP1_ALL18_RIFLES_EXPORT_DONE")
