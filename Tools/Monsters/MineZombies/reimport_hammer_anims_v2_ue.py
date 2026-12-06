"""Re-import ONLY the 3 V2 zero-twist Short-Hammer 60fps AnimSequences into /Game/Monsters/MineZombies/Animations/."""
from __future__ import annotations

import json
import time
from pathlib import Path

import unreal as u

ANIM_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\Exports\Animations")
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\MineZombies\HammerMiner_V1_20261206")
PROD_DIR.mkdir(parents=True, exist_ok=True)
DEST = "/Game/Monsters/MineZombies"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
TOOLS = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary


def main() -> None:
    sk = u.load_asset(f"{DEST}/Meshes/SK_MinerZombie_Base")
    skel = sk.get_editor_property("skeleton")
    assert skel is not None, "Missing SK_MinerZombie_Base skeleton!"

    imported = {}
    for clip_name in ("A_HammerMiner_Attack", "A_HammerMiner_Attack_B", "A_HammerMiner_Attack_C"):
        fbx_path = ANIM_DIR / f"{clip_name}.fbx"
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
            ("convert_scene_unit", True),
            ("use_default_sample_rate", False),
            ("custom_sample_rate", 60),
        ):
            try:
                adata.set_editor_property(k, v)
            except Exception:
                pass
        at = u.AssetImportTask()
        at.filename = str(fbx_path)
        at.destination_name = clip_name
        at.destination_path = f"{DEST}/Animations"
        at.automated = True
        at.replace_existing = True
        at.save = False
        at.options = aopts
        TOOLS.import_asset_tasks([at])

        aseq = u.load_asset(f"{DEST}/Animations/{clip_name}")
        assert isinstance(aseq, u.AnimSequence), f"Failed importing {clip_name}"
        assert EAL.save_loaded_asset(aseq, only_if_is_dirty=False), f"Failed saving {clip_name}"
        imported[clip_name] = {
            "path": aseq.get_path_name(),
            "length_s": round(float(aseq.get_play_length()), 3),
        }
        print(f"V2_REIMPORTED: {clip_name} -> {imported[clip_name]}")

    (PROD_DIR / "import_receipt_anims_v2.json").write_text(
        json.dumps({"version": "V2_ZeroTwist_20261206", "animations": imported, "timestamp": time.time()}, indent=2),
        encoding="utf-8",
    )
    print("V2_ANIMS_REIMPORT_OK!")


if __name__ == "__main__":
    main()
