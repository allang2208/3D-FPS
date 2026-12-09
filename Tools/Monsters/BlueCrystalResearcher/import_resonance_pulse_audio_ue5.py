"""Import BlueCrystalResearcher user-provided ResonancePulse WAV and audit all V9 Audio/VFX assets.
Safe to execute inside a live UnrealEditor via Tools/AssetPipeline/mcp_call_codex.ps1 OR headless commandlet.
"""
import os
import sys
import unreal

WAV_SRC = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalResearcher\Audio\S_CrystalResearcher_ResonancePulse.wav"
DEST_PATH = "/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio"
ASSET_NAME = "S_CrystalResearcher_ResonancePulse"
FULL_ASSET = f"{DEST_PATH}/{ASSET_NAME}"

AUDIT_ASSETS = [
    FULL_ASSET,
    "/Game/Skills/IceSpike/S_IceImpact",
    "/Game/Skills/IceSpike/P_IceSpikeImpact",
    "/Game/Skills/IceSpike/SM_IceShard",
    "/Game/Skills/IceSpike/FrostV2/M_IceSpikeHeartV3",
    "/Game/Skills/IceWall/SlamV3/NS_IceWallLanding",
    "/Game/Skills/AbsoluteZero/SM_AZ_GlacierSpire_01",
    "/Game/Skills/AbsoluteZero/SM_AZ_GlacierSpire_02",
    "/Game/Skills/AbsoluteZero/SM_AZ_GlacierSpire_03",
    "/Game/Skills/AbsoluteZero/SM_AZ_IceFangCluster",
    "/Game/Skills/AbsoluteZero/M_FrostSurfaceSheet",
    "/Game/Skills/AbsoluteZero/M_AbsoluteZeroSigil",
    "/Game/Skills/AbsoluteZero/NS_AbsoluteZeroInwardMist",
    "/Game/Skills/AbsoluteZero/NS_AbsoluteZeroBurstWave",
    "/Game/Skills/AbsoluteZero/M_AbsoluteZeroSpire",
    "/Game/Skills/AbsoluteZero/M_AbsoluteZeroSpireShell",
    "/Game/Skills/AbsoluteZero/M_AbsoluteZeroShockRing",
    "/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/MI_CrystalResearcher_Crystal",
    "/Game/Monsters/MineZombies/BlueCrystalResearcher/Props/SM_CrystalResearcher_Needle",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Crystal",
    "/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Shockwave",
]


def main():
    if not os.path.isfile(WAV_SRC):
        raise RuntimeError(f"Missing WAV source: {WAV_SRC}")

    lib = unreal.EditorAssetLibrary
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    lib.make_directory(DEST_PATH)
    print(f"PRE_EXISTS={lib.does_asset_exist(FULL_ASSET)} WAV_SIZE={os.path.getsize(WAV_SRC)}")

    task = unreal.AssetImportTask()
    task.filename = WAV_SRC
    task.destination_path = DEST_PATH
    task.destination_name = ASSET_NAME
    task.replace_existing = True
    task.replace_existing_settings = True
    task.automated = True
    task.save = False
    task.factory = unreal.SoundFactory()

    tools.import_asset_tasks([task])
    print(f"IMPORTED_PATHS={list(task.imported_object_paths)}")

    target_path = task.imported_object_paths[0] if task.imported_object_paths else FULL_ASSET
    asset = unreal.load_asset(target_path)
    if not asset:
        # Force clean delete + fresh import if stale SoundWave blocked replace
        if lib.does_asset_exist(FULL_ASSET):
            lib.delete_asset(FULL_ASSET)
            task2 = unreal.AssetImportTask()
            task2.filename = WAV_SRC
            task2.destination_path = DEST_PATH
            task2.destination_name = ASSET_NAME
            task2.replace_existing = True
            task2.automated = True
            task2.save = False
            task2.factory = unreal.SoundFactory()
            tools.import_asset_tasks([task2])
            print(f"RETRY_PATHS={list(task2.imported_object_paths)}")
            if task2.imported_object_paths:
                asset = unreal.load_asset(task2.imported_object_paths[0])

    if not isinstance(asset, unreal.SoundWave):
        raise RuntimeError(f"Failed to import SoundWave at {FULL_ASSET}: got {asset}")

    asset.modify()
    asset.set_editor_property("looping", False)
    asset.set_editor_property("volume", 1.0)
    asset.set_editor_property("compression_quality", 85)
    asset.set_editor_property("loading_behavior", unreal.SoundWaveLoadingBehavior.RETAIN_ON_LOAD)
    saved = unreal.EditorLoadingAndSavingUtils.save_packages([asset.get_outer()], only_dirty=False)
    dur = float(asset.get_editor_property("duration"))
    print(f"IMPORT_OK: {asset.get_path_name()} duration={dur:.3f}s saved={saved}")

    # Audit every V9 asset path & verify ISM usage flag on parent crystal material
    missing = []
    for path in AUDIT_ASSETS:
        obj = unreal.load_asset(path)
        if not obj:
            missing.append(path)
            print(f"MISSING_ASSET: {path}")
        else:
            extra = ""
            if isinstance(obj, unreal.Material):
                ism_flag = bool(obj.get_editor_property("used_with_instanced_static_meshes"))
                extra = f" bUsedWithISM={ism_flag}"
                if path.endswith("M_BlueCrystalSpider_Crystal") and not ism_flag:
                    obj.set_editor_property("used_with_instanced_static_meshes", True)
                    lib.save_loaded_asset(obj, only_if_is_dirty=False)
                    extra += " -> ENABLED_AND_SAVED"
            print(f"ASSET_OK: {path} ({obj.get_class().get_name()}){extra}")

    print(f"AUDIT_SUMMARY: total={len(AUDIT_ASSETS)} missing={len(missing)}")
    if missing:
        raise RuntimeError(f"Missing assets: {missing}")


if __name__ == "__main__":
    main()
