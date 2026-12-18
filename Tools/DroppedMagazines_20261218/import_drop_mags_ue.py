import json
import os
from pathlib import Path
import unreal

WORK = Path(r"d:\FPS3D\FPSGAME\Work\DroppedMagazines_20261218")
MANIFEST = json.loads((WORK / "drop_mag_fbx_manifest.json").read_text(encoding="utf8"))
DEST_DIR = "/Game/Weapons/DroppedMagazines_20261218"

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)

receipt = {}
errors = []

for key, info in MANIFEST.items():
    if "error" in info:
        errors.append(f"{key}: {info['error']}")
        continue

    fbx_path = info["fbx"]
    asset_name = f"SM_DropMag_{key}"
    asset_path = f"{DEST_DIR}/{asset_name}"

    ui = unreal.FbxImportUI()
    ui.import_mesh = True
    ui.import_as_skeletal = False
    # import_materials=True is required so UE5 preserves multi-material sections
    # (e.g. Saiga12K brass/plastic shells, ASH12 baseplate, LMG201 cloth+mount);
    # we immediately reassign existing weapon materials and delete any transient dummy mats!
    ui.import_materials = True
    ui.import_textures = False
    ui.import_animations = False
    ui.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH

    smd = ui.static_mesh_import_data
    smd.combine_meshes = True
    smd.auto_generate_collision = True
    smd.generate_lightmap_u_vs = False
    smd.remove_degenerates = True
    smd.build_reversed_index_buffer = False
    smd.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    smd.normal_generation_method = unreal.FBXNormalGenerationMethod.MIKK_T_SPACE
    smd.transform_vertex_to_absolute = True

    task = unreal.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = DEST_DIR
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = ui

    asset_tools.import_asset_tasks([task])
    sm = unreal.load_asset(asset_path)
    if not sm:
        errors.append(f"{key}: failed to load imported asset {asset_path}")
        continue

    # Load source SkeletalMesh to copy exact default MaterialInterface per canonical MaterialSlotName
    sk = unreal.load_asset(info["sk_path"])
    sk_mat_by_slot = {}
    if sk:
        for sk_mat in sk.materials:
            sk_mat_by_slot[str(sk_mat.material_slot_name)] = sk_mat.material_interface

    expected_slots = info["slots"]
    static_mats = list(sm.get_editor_property("static_materials"))
    assigned = {}
    all_opaque_or_masked = True

    for idx, sm_mat in enumerate(static_mats):
        cur_name = str(sm_mat.material_slot_name)
        canon = cur_name
        if cur_name not in sk_mat_by_slot:
            # Match against expected_slots by case-insensitive or prefix
            for es in expected_slots:
                if es.lower() == cur_name.lower() or cur_name.startswith(es):
                    canon = es
                    break
            if canon not in sk_mat_by_slot and idx < len(expected_slots):
                canon = expected_slots[idx]
        mat = sk_mat_by_slot.get(canon)
        if not mat and canon in info.get("slot_materials", {}):
            mat = unreal.load_asset(info["slot_materials"][canon])
        sm_mat.material_slot_name = unreal.Name(canon)
        if mat:
            sm_mat.material_interface = mat
            try:
                bm = mat.get_blend_mode()
                if bm not in (unreal.BlendMode.BLEND_OPAQUE, unreal.BlendMode.BLEND_MASKED):
                    all_opaque_or_masked = False
            except Exception:
                pass
            assigned[canon] = mat.get_path_name()
        else:
            errors.append(f"{key}: missing material for slot {canon}")
            assigned[canon] = None

    sm.set_editor_property("static_materials", static_mats)

    # Enable Nanite on high-poly opaque dropped magazines (>= 15k tris) for zero GPU bottleneck
    # when multiple magazines rest on the ground.
    enable_nanite = (info["tris"] >= 15000) and all_opaque_or_masked
    try:
        ns = sm_sub.get_nanite_settings(sm)
        if ns is not None:
            ns.enabled = bool(enable_nanite)
            sm_sub.set_nanite_settings(sm, ns, True)
    except Exception as ex:
        unreal.log_warning(f"Nanite setting skipped for {key}: {ex}")

    eal.save_loaded_asset(sm, only_if_is_dirty=False)

    bb = sm.get_bounding_box()
    ue_sz = [round(float(bb.max.x - bb.min.x), 2), round(float(bb.max.y - bb.min.y), 2), round(float(bb.max.z - bb.min.z), 2)]
    exp_sz = info["ue_local_size_cm"]
    sz_err = round(max(abs(ue_sz[i] - exp_sz[i]) for i in range(3)), 3)

    if len(assigned) != len(expected_slots):
        errors.append(f"{key}: slot count mismatch got={list(assigned.keys())} expected={expected_slots}")

    receipt[key] = {
        "asset_path": asset_path,
        "bone": info["bone"],
        "tris": info["tris"],
        "nanite": enable_nanite,
        "slots": assigned,
        "ue_size_cm": ue_sz,
        "expected_size_cm": exp_sz,
        "size_err_cm": sz_err,
    }
    unreal.log(f"IMPORTED {asset_name:24s} bone={info['bone']:20s} tris={info['tris']:5d} nanite={int(enable_nanite)} sz={ue_sz} err={sz_err}cm slots={list(assigned.keys())}")

# Delete any transient auto-created dummy materials in DEST_DIR so ONLY the 18 StaticMeshes remain!
deleted_dummies = []
for p in eal.list_assets(DEST_DIR, recursive=True, include_folder=False):
    pkg = p.split(".")[0]
    if not os.path.basename(pkg).startswith("SM_DropMag_"):
        if eal.delete_asset(pkg):
            deleted_dummies.append(pkg)
unreal.log(f"CLEANED_DUMMY_MATERIALS count={len(deleted_dummies)}")

out_data = {"receipt": receipt, "errors": errors, "count": len(receipt), "deleted_dummies": len(deleted_dummies)}
(WORK / "import_receipt.json").write_text(json.dumps(out_data, indent=2), encoding="utf8")
unreal.log(f"IMPORT_DROP_MAGS_DONE count={len(receipt)} errors={len(errors)}")
if errors:
    for e in errors:
        unreal.log_error(f"IMPORT_ERR: {e}")
