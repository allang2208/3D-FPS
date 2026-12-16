"""Step 8: UE 5.8 Headless (-NullRHI) Import of Updated SK_LanternHusk (Leg-Skinned Robe + Extended Shins + PhysicsAsset)
and All 8 Polished 60fps State-Machine AnimSequences into /Game/Monsters/LanternHusk/.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import unreal as u

SRC_MESH_FBX = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\LanternHusk\V1_WitchRobeBase\SK_LanternHusk.fbx"
MASTERS_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\LanternHusk\ColabMotion_20261214\Masters")
PROD_DIR     = Path(r"F:\FPSGAMEData\ArtProduction\LanternHusk\ColabMotion_20261214")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = PROD_DIR / "ue5_anims_import_receipt.json"

DEST = "/Game/Monsters/LanternHusk"
ANIM_DEST = DEST + "/Animations"

TOOLS = u.AssetToolsHelpers.get_asset_tools()
LIB = u.EditorAssetLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)

ANIM_SPECS = [
    ("A_LanternHusk_Idle",            True),
    ("A_LanternHusk_Walk",            True),
    ("A_LanternHusk_Chase",           True),
    ("A_LanternHusk_AttackLeftAxe",   False),
    ("A_LanternHusk_AttackRightHook", False),
    ("A_LanternHusk_AttackArcaneOrb", False),
    ("A_LanternHusk_Hit",             False),
    ("A_LanternHusk_Death",           False),
]


def import_fbx(src_path: str, name: str, dest_dir: str, opts):
    task = u.AssetImportTask()
    task.filename = src_path
    task.destination_path = dest_dir
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])
    obj = u.load_asset(f"{dest_dir}/{name}")
    if not obj:
        raise RuntimeError(f"FBX import failed: {dest_dir}/{name} from {src_path}")
    return obj


def main():
    # Force classic FbxFactory so UE 5.8 strictly honors custom_sample_rate=60 & skeleton binding!
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

    # 1. Load existing Skeleton & 12 Substrate SM6 Material Instances
    sk_skel = u.load_asset(f"{DEST}/SK_LanternHusk_Skeleton")
    assert sk_skel, "Missing SK_LanternHusk_Skeleton!"

    slot_map = {
        "M_LanternHusk_BlackRobe":   ("MI_LanternHusk_BlackRobe",   u.load_asset(f"{DEST}/Materials/MI_LanternHusk_BlackRobe")),
        "M_LanternHusk_RobeLining":  ("MI_LanternHusk_RobeLining",  u.load_asset(f"{DEST}/Materials/MI_LanternHusk_RobeLining")),
        "M_LanternHusk_BodySkin":    ("MI_LanternHusk_BodySkin",    u.load_asset(f"{DEST}/Materials/MI_LanternHusk_BodySkin")),
        "M_LanternHusk_ForearmSkin": ("MI_LanternHusk_ForearmSkin", u.load_asset(f"{DEST}/Materials/MI_LanternHusk_ForearmSkin")),
        "M_LanternHusk_SeveredHand": ("MI_LanternHusk_SeveredHand", u.load_asset(f"{DEST}/Materials/MI_LanternHusk_SeveredHand")),
        "M_LanternHusk_ForgedIron":  ("MI_LanternHusk_ForgedIron",  u.load_asset(f"{DEST}/Materials/MI_LanternHusk_ForgedIron")),
        "M_LanternHusk_NeckFlesh":   ("MI_LanternHusk_NeckFlesh",   u.load_asset(f"{DEST}/Materials/MI_LanternHusk_NeckFlesh")),
        "M_LanternHusk_BlackSuture": ("MI_LanternHusk_BlackSuture", u.load_asset(f"{DEST}/Materials/MI_LanternHusk_BlackSuture")),
        "M_LanternHusk_ArcaneCore":  ("MI_LanternHusk_ArcaneCore",  u.load_asset(f"{DEST}/Materials/MI_LanternHusk_ArcaneCore")),
        "M_LanternHusk_CrackedGlass":("MI_LanternHusk_CrackedGlass",u.load_asset(f"{DEST}/Materials/MI_LanternHusk_CrackedGlass")),
        "M_LanternHusk_Axe":         ("MI_LanternHusk_Axe",         u.load_asset(f"{DEST}/Materials/MI_LanternHusk_Axe")),
        "M_LanternHusk_PruningHook": ("MI_LanternHusk_PruningHook", u.load_asset(f"{DEST}/Materials/MI_LanternHusk_PruningHook")),
    }
    for k, (mn, mi) in slot_map.items():
        assert mi, f"Missing material instance: {mn}"

    # 2. Re-import updated SK_LanternHusk.fbx (with leg-skinned LowerBlackRobe + extended shins + PhysicsAsset!)
    sk_opts = u.FbxImportUI()
    sk_opts.automated_import_should_detect_type = False
    sk_opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    sk_opts.import_as_skeletal = True
    sk_opts.import_mesh = True
    sk_opts.import_animations = False
    sk_opts.import_materials = False
    sk_opts.import_textures = False
    sk_opts.skeleton = sk_skel
    sk_opts.create_physics_asset = True
    sk_data = sk_opts.skeletal_mesh_import_data
    sk_data.set_editor_property("convert_scene", True)
    sk_data.set_editor_property("convert_scene_unit", True)
    sk_data.set_editor_property("import_uniform_scale", 1.0)
    sk_data.set_editor_property("import_morph_targets", True)
    sk_data.set_editor_property("use_t0_as_ref_pose", True)
    sk_data.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

    mesh = import_fbx(SRC_MESH_FBX, "SK_LanternHusk", DEST, sk_opts)
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    def bind_slots():
        slots = list(mesh.get_editor_property("materials"))
        bound = []
        for i, sl in enumerate(slots):
            imp_name = str(sl.get_editor_property("imported_material_slot_name"))
            cur_name = str(sl.material_slot_name)
            key = imp_name if (imp_name and imp_name != "None") else cur_name
            matched = None
            for k, pair in slot_map.items():
                if k in key or pair[0] in key:
                    matched = pair
                    break
            if not matched:
                raise RuntimeError(f"Unmatched slot[{i}]: imp={imp_name}, cur={cur_name}")
            sl.material_slot_name = u.Name(matched[0])
            sl.material_interface = matched[1]
            slots[i] = sl
            bound.append(matched[0])
        mesh.set_editor_property("materials", slots)
        return bound

    bind_slots()
    mesh.set_editor_property("enable_per_poly_collision", False)
    build = SK_SUB.get_lod_build_settings(mesh, 0)
    build.set_editor_property("recompute_normals", False)
    build.set_editor_property("recompute_tangents", True)
    build.set_editor_property("use_mikk_t_space", True)
    build.set_editor_property("use_full_precision_u_vs", True)
    SK_SUB.set_lod_build_settings(mesh, 0, build)
    if not SK_SUB.regenerate_lod(mesh, 3, False, False):
        raise RuntimeError("3-LOD regeneration failed!")
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")
    bound_slots = bind_slots()

    # Fallback: if FBX reimport reused null physics_asset, assign or note WitchRebuilt-compatible physics asset
    pa = mesh.get_editor_property("physics_asset")
    if pa is None:
        pa_cand = u.load_asset(f"{DEST}/SK_LanternHusk_PhysicsAsset")
        if pa_cand:
            mesh.set_editor_property("physics_asset", pa_cand)
            pa = pa_cand

    LIB.save_loaded_asset(mesh, False)
    LIB.save_loaded_asset(sk_skel, False)
    if pa:
        LIB.save_loaded_asset(pa, False)

    # 3. Import all 8 60fps State-Machine AnimSequences!
    imported_anims = []
    for anim_name, is_loop in ANIM_SPECS:
        fbx_p = MASTERS_DIR / f"{anim_name}.fbx"
        assert fbx_p.exists(), f"Missing FBX: {fbx_p}"

        an_opts = u.FbxImportUI()
        an_opts.automated_import_should_detect_type = False
        an_opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
        an_opts.import_as_skeletal = False
        an_opts.import_mesh = False
        an_opts.import_animations = True
        an_opts.skeleton = sk_skel
        an_data = an_opts.anim_sequence_import_data
        an_data.set_editor_property("convert_scene", True)
        an_data.set_editor_property("convert_scene_unit", True)
        an_data.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        an_data.set_editor_property("use_default_sample_rate", False)
        an_data.set_editor_property("custom_sample_rate", 60)
        an_data.set_editor_property("do_not_import_curve_with_zero", False)
        an_data.set_editor_property("delete_existing_morph_target_curves", False)

        seq = import_fbx(str(fbx_p), anim_name, ANIM_DEST, an_opts)
        seq.set_editor_property("enable_root_motion", False)
        seq.set_editor_property("force_root_lock", True)
        try:
            seq.set_preview_mesh(mesh)
        except Exception:
            pass
        LIB.save_loaded_asset(seq, False)

        try:
            n_frames = int(u.AnimationLibrary.get_num_frames(seq))
        except Exception:
            n_frames = int(round(float(seq.get_play_length()) * 60.0)) + 1
        info = {
            "name": anim_name,
            "path": seq.get_path_name(),
            "loop": is_loop,
            "play_length_s": round(float(seq.get_play_length()), 4),
            "num_frames": n_frames,
        }
        imported_anims.append(info)
        u.log("IMPORTED_LH_ANIM: " + json.dumps(info))

    receipt = {
        "dest": DEST,
        "mesh": {
            "path": mesh.get_path_name(),
            "skeleton": sk_skel.get_path_name(),
            "physics_asset": pa.get_path_name() if pa else None,
            "height_cm": round(float(mesh.get_bounds().box_extent.z) * 2.0, 2),
            "lod_count": int(SK_SUB.get_lod_count(mesh)),
            "lod_verts": [int(SK_SUB.get_num_verts(mesh, i)) for i in range(int(SK_SUB.get_lod_count(mesh)))],
            "bound_slots": bound_slots,
        },
        "animations": imported_anims,
        "runtime_tested": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    u.log("STEP8_LH_UE5_ANIMS_IMPORT=PASS count=" + str(len(imported_anims)))
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
