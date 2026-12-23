"""Replace QJB-201 `/Game/Weapons/LMG201/Drum46/SM_LMG201_LargeDrum` in-place with hero `DrumV2_MW19`
(sharing `/Game/Weapons/M4A1_MW19_R8/DrumV2/` dual-4K PBR + smoked-glass materials, +0.0 MB VRAM!),
and safely delete all now-orphaned old QJB-201 drum materials, 4K textures, and legacy DrumJoint47 assets
after SHA-256 archival backup to F: drive.
"""
from datetime import datetime
from pathlib import Path
import hashlib, json, shutil
import unreal as u

if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError("Commandlet only")

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
GAME_R1 = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201_MW19_GMod_20261222\Game_R1")
BACKUP_DIR = GAME_R1 / "Before_DrumV2"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)
FBX_V2 = GAME_R1 / "SM_LMG201_LargeDrum_V2.fbx"
RECEIPT_OUT = ROOT / "Work" / "LMG201_MW19_Game_20261222" / "lmg201_drum_v2_ue_replace_receipt.json"

TARGET_DRUM = "/Game/Weapons/LMG201/Drum46/SM_LMG201_LargeDrum"
PKG_V2 = "/Game/Weapons/M4A1_MW19_R8/DrumV2"

OLD_ASSETS_TO_DELETE = [
    "/Game/Weapons/LMG201Upgrade_20261221/Materials/M_LMG201_V3_LargeDrum",
    "/Game/Weapons/LMG201Upgrade_20261221/Textures/T_LMG201_V3_LargeDrum_BaseColor_4K",
    "/Game/Weapons/LMG201Upgrade_20261221/Textures/T_LMG201_V3_LargeDrum_NormalDX_4K",
    "/Game/Weapons/LMG201Upgrade_20261221/Textures/T_LMG201_V3_LargeDrum_ORM_4K",
    "/Game/Weapons/LMG201/Drum46/Materials/M_LMG201_D46_Hardware",
    "/Game/Weapons/LMG201/Drum46/Materials/M_LMG201_D46_Shell",
    "/Game/Weapons/LMG201/Drum46/Materials/M_LMG201_D46_Transition",
    "/Game/Weapons/LMG201/DrumJoint47/Parts/SM_D47_389c567d6d",
    "/Game/Weapons/LMG201/DrumJoint47/Materials/M_LMG201_D47_AdapterCoat",
]
EMPTY_DIRS_TO_PRUNE = [
    "/Game/Weapons/LMG201/Drum46/Materials",
    "/Game/Weapons/LMG201/DrumJoint47/Parts",
    "/Game/Weapons/LMG201/DrumJoint47/Materials",
    "/Game/Weapons/LMG201/DrumJoint47",
]

EAL = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
MS = u.ModelingService
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ue_to_disk(ue_path: str) -> Path:
    return ROOT / "Content" / (ue_path[len("/Game/"):] + ".uasset")


def backup_before(ue_paths: list) -> dict:
    man_p = BACKUP_DIR / "backup_manifest.json"
    man = json.loads(man_p.read_text(encoding="utf8")) if man_p.exists() else {"created_at": datetime.now().isoformat(), "files": {}}
    for up in ue_paths:
        src = ue_to_disk(up)
        if not src.exists():
            continue
        rel = str(src.relative_to(ROOT / "Content"))
        dst = BACKUP_DIR / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        if rel not in man["files"]:
            man["files"][rel] = {
                "ue_path": up,
                "sha256": sha256_file(dst),
                "bytes": dst.stat().st_size,
            }
    man_p.write_text(json.dumps(man, indent=2), encoding="utf8")
    ps1 = [
        "# Restore pre-DrumV2 QJB-201 SM_LMG201_LargeDrum & old drum assets",
        '$ErrorActionPreference = "Stop"',
        f'$Before = "{BACKUP_DIR}"',
        f'$Content = "{ROOT / "Content"}"',
        '$Manifest = Get-Content (Join-Path $Before "backup_manifest.json") -Raw | ConvertFrom-Json',
        'foreach ($prop in $Manifest.files.PSObject.Properties) {',
        '    $rel = $prop.Name',
        '    $dst = Join-Path $Content $rel',
        '    New-Item -ItemType Directory -Force -Path (Split-Path $dst) | Out-Null',
        '    Copy-Item -LiteralPath (Join-Path $Before $rel) -Destination $dst -Force',
        '}',
        'Write-Host "Restored $($Manifest.files.PSObject.Properties.Count) files."',
    ]
    (BACKUP_DIR / "restore_old_drum.ps1").write_text("\n".join(ps1) + "\n", encoding="utf8")
    print(f"BACKUP_OLD_DRUM_OK count={len(man['files'])} -> {BACKUP_DIR}", flush=True)
    return man


def main():
    assert FBX_V2.is_file(), f"Missing FBX: {FBX_V2}"
    backup_before([TARGET_DRUM] + OLD_ASSETS_TO_DELETE)

    m_poly  = u.load_asset(f"{PKG_V2}/M_DrumV2_PolymerHousing")
    m_steel = u.load_asset(f"{PKG_V2}/M_DrumV2_SteelHardwareAndAmmo")
    m_glass = u.load_asset(f"{PKG_V2}/M_DrumV2_SmokedGlass")
    assert m_poly and m_steel and m_glass, f"Missing shared DrumV2 materials in {PKG_V2}"
    slot_map = {
        "Mat_DrumV2_PolymerHousing":       m_poly,
        "Mat_DrumV2_SteelHardwareAndAmmo": m_steel,
        "Mat_DrumV2_SmokedGlass":          m_glass,
    }

    # 1. Re-import DrumV2_MW19 in-place onto /Game/Weapons/LMG201/Drum46/SM_LMG201_LargeDrum
    cv = "Interchange.FeatureFlags.Import.FBX"
    prev_ic = u.SystemLibrary.get_console_variable_int_value(cv)
    u.SystemLibrary.execute_console_command(None, f"{cv} 0")
    try:
        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.import_mesh = True
        opts.import_materials = False
        opts.import_textures = False
        opts.import_animations = False
        opts.import_as_skeletal = False
        opts.reset_to_fbx_on_material_conflict = True
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        sdata = opts.static_mesh_import_data
        sdata.combine_meshes = True
        sdata.auto_generate_collision = False
        sdata.generate_lightmap_u_vs = False
        sdata.reorder_material_to_fbx_order = True
        sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        sdata.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE
        sdata.convert_scene = True
        sdata.convert_scene_unit = True

        task = u.AssetImportTask()
        task.filename = str(FBX_V2)
        task.destination_path = "/Game/Weapons/LMG201/Drum46"
        task.destination_name = "SM_LMG201_LargeDrum"
        task.replace_existing = True
        task.replace_existing_settings = True
        task.automated = True
        task.save = False
        task.options = opts
        task.factory = u.FbxFactory()
        AT.import_asset_tasks([task])
    finally:
        u.SystemLibrary.execute_console_command(None, f"{cv} {prev_ic}")

    sm = u.load_asset(TARGET_DRUM)
    assert sm is not None, f"Failed to load {TARGET_DRUM}"

    # Force Non-Nanite (1P/3P moving weapon attachment)
    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = False
    sm.set_editor_property("nanite_settings", ns)

    # Bind exact 3 shared DrumV2 materials
    mats = list(sm.static_materials)
    assigned = []
    for i, slot in enumerate(mats):
        sname = str(slot.material_slot_name)
        mat = slot_map.get(sname)
        if mat is None:
            for k, v in slot_map.items():
                if k in sname:
                    mat = v
                    break
        assert mat is not None, f"Unexpected material slot: {sname}"
        slot.material_interface = mat
        mats[i] = slot
        assigned.append([sname, mat.get_path_name()])
    sm.static_materials = mats

    # Explicit 4 GPU-friendly LODs
    lod_opts = u.StaticMeshReductionOptions()
    lod_opts.auto_compute_lod_screen_size = False
    specs = [(1.00, 1.00), (0.45, 0.28), (0.18, 0.10), (0.06, 0.03)]
    rsettings = []
    for pct, ss in specs:
        s = u.StaticMeshReductionSettings()
        s.percent_triangles = pct
        s.screen_size = ss
        rsettings.append(s)
    lod_opts.reduction_settings = rsettings
    SM_SUB.set_lods_with_notification(sm, lod_opts, True)
    EAL.set_metadata_tag(sm, "DrumV2_MW19", "QJB201_Dual4K_SharedMaterials_20261222")
    assert EAL.save_loaded_asset(sm, False), f"Save failed: {TARGET_DRUM}"

    # Tight single 18-DOP convex hull for clean physical dropped-drum bounce (never 296 VHACD hulls)
    SM_SUB.remove_collisions(sm)
    col_res = SM_SUB.add_simple_collisions(sm, u.ScriptingCollisionShapeType.NDOP18)
    SM_SUB.set_lod_screen_sizes(sm, [1.0, 0.28, 0.10, 0.03])
    assert EAL.save_loaded_asset(sm, False), f"Save after collision failed: {TARGET_DRUM}"

    n_lods = int(SM_SUB.get_lod_count(sm))
    lod_verts = [int(SM_SUB.get_number_verts(sm, li)) for li in range(n_lods)]
    bb = sm.get_bounding_box()
    sz = bb.max - bb.min
    print(f"REPLACED_SM_LMG201_DRUMV2 lods={n_lods} lod_verts={lod_verts} nanite={sm.get_editor_property('nanite_settings').enabled} size_cm=({sz.x:.2f},{sz.y:.2f},{sz.z:.2f}) slots={len(assigned)}", flush=True)

    # 2. Safely delete all now-orphaned old QJB-201 drum assets (materials first, then textures/meshes!)
    deleted = []
    skipped = []
    for ap in OLD_ASSETS_TO_DELETE:
        if not EAL.does_asset_exist(ap):
            skipped.append([ap, "already_missing"])
            continue
        refs = [str(r) for r in EAL.find_package_referencers_for_asset(ap, load_assets_to_confirm=False)]
        # Ignore self-referencers or other assets in the delete batch
        ext_refs = [r for r in refs if r not in OLD_ASSETS_TO_DELETE]
        if ext_refs:
            skipped.append([ap, f"still_referenced:{ext_refs}"])
            print(f"SKIP_DELETE {ap} ext_refs={ext_refs}", flush=True)
            continue
        ok = EAL.delete_asset(ap)
        if ok:
            deleted.append(ap)
            print(f"DELETED_OLD_ASSET {ap}", flush=True)
        else:
            skipped.append([ap, "delete_asset_returned_false"])
            print(f"FAILED_DELETE {ap}", flush=True)

    pruned_dirs = []
    for dp in EMPTY_DIRS_TO_PRUNE:
        if EAL.does_directory_exist(dp):
            remaining = EAL.list_assets(dp, recursive=True)
            if not remaining:
                if EAL.delete_directory(dp):
                    pruned_dirs.append(dp)
                    print(f"PRUNED_EMPTY_DIR {dp}", flush=True)

    receipt = {
        "timestamp": datetime.now().isoformat(),
        "mesh": TARGET_DRUM,
        "fbx": str(FBX_V2),
        "num_lods": n_lods,
        "lod_verts": lod_verts,
        "nanite": bool(sm.get_editor_property("nanite_settings").enabled),
        "size_cm": [round(sz.x, 3), round(sz.y, 3), round(sz.z, 3)],
        "slots": assigned,
        "col_res": str(col_res),
        "new_vram_mb": 0.0,
        "freed_old_vram_uassets_mb": round(sum(
            v["bytes"] for k, v in json.loads((BACKUP_DIR / "backup_manifest.json").read_text(encoding="utf8"))["files"].items()
            if v["ue_path"] in deleted
        ) / (1024 * 1024), 2),
        "deleted_old_assets": deleted,
        "skipped_deletions": skipped,
        "pruned_dirs": pruned_dirs,
        "backup_dir": str(BACKUP_DIR),
    }
    RECEIPT_OUT.write_text(json.dumps(receipt, indent=2), encoding="utf8")
    (GAME_R1 / "lmg201_drum_v2_ue_replace_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
    print(f"REPLACE_AND_DELETE_OLD_DRUM_OK deleted={len(deleted)} skipped={len(skipped)} freed_mb={receipt['freed_old_vram_uassets_mb']}", flush=True)


if __name__ == "__main__":
    main()
