"""Fast headless UE 5.8 importer for the 8x 60fps BlueCrystalResearcher AnimSequences ONLY.
Preserves SK_BlueCrystalResearcher, all 11 SM6 materials, 36 textures, and the 40-body Hybrid PhysicsAsset!
Run with: -ExecCmds="Interchange.FeatureFlags.Import.FBX 0"
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

ANIM_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalResearcher\Exports\Animations")
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalResearcher")
DEST = "/Game/Monsters/MineZombies/BlueCrystalResearcher"
SKEL_PATH = f"{DEST}/Meshes/SK_BlueCrystalResearcher_Skeleton"

TOOLS = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary


def main():
    skel = u.load_asset(SKEL_PATH)
    if not isinstance(skel, u.Skeleton):
        raise RuntimeError(f"Skeleton not found: {SKEL_PATH}")

    dest_dir = f"{DEST}/Animations"
    EAL.make_directory(dest_dir)
    fbx_files = sorted(ANIM_DIR.glob("A_CrystalResearcher_*.fbx"))
    if len(fbx_files) != 8:
        raise RuntimeError(f"Expected 8 animations, found {len(fbx_files)}")

    results = {}
    for fbx_path in fbx_files:
        name = fbx_path.stem
        aopts = u.FbxImportUI()
        aopts.automated_import_should_detect_type = False
        aopts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
        aopts.import_as_skeletal = False
        aopts.import_mesh = False
        aopts.import_materials = False
        aopts.import_textures = False
        aopts.import_animations = True
        aopts.skeleton = skel
        adata = aopts.anim_sequence_import_data
        for k, v in (
            ("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME),
            ("import_meshes_in_bone_hierarchy", False),
            ("convert_scene", True),
            ("convert_scene_unit", False),
            ("import_uniform_scale", 1.0),
            ("use_default_sample_rate", False),
            ("custom_sample_rate", 60),
        ):
            try:
                adata.set_editor_property(k, v)
            except Exception:
                pass
        at = u.AssetImportTask()
        at.filename = str(fbx_path)
        at.destination_name = name
        at.destination_path = dest_dir
        at.automated = True
        at.replace_existing = True
        at.save = False
        at.options = aopts
        TOOLS.import_asset_tasks([at])

        aseq = u.load_asset(f"{dest_dir}/{name}")
        if not isinstance(aseq, u.AnimSequence):
            raise RuntimeError(f"AnimSequence import failed: {name}")
        for k, v in (("enable_root_motion", False), ("force_root_lock", True)):
            try:
                aseq.set_editor_property(k, v)
            except Exception:
                pass
        EAL.save_loaded_asset(aseq, False)
        dur = float(aseq.get_play_length())
        results[name] = {"path": aseq.get_path_name(), "seconds": round(dur, 3)}
        u.log(f"[OK][V6 ColabAnim] {name}: {dur:.3f}s")

    out = PROD_DIR / "anims_v6_import_receipt.json"
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"[ALL DONE] Imported all 8x 60fps AnimSequences -> {out}")


if __name__ == "__main__":
    main()
