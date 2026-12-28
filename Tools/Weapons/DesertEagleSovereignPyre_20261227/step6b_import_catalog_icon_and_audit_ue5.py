"""Step 6b (UE 5.8 -NullRHI): Import catalog icon PNG -> /Game/ColdSteelData/Icons/ue_desert_eagle_de50_sovereign_pyre.uasset
matching existing catalog icon compression & UI settings, and run full game-integration audit."""
import json
from pathlib import Path
import unreal as u

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()

PNG_PATH = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\ue_desert_eagle_de50_sovereign_pyre.png")
assert PNG_PATH.exists() and PNG_PATH.stat().st_size > 10000, f"Missing catalog icon PNG: {PNG_PATH}"

task = u.AssetImportTask()
task.filename = str(PNG_PATH)
task.destination_path = "/Game/ColdSteelData/Icons"
task.destination_name = "ue_desert_eagle_de50_sovereign_pyre"
task.replace_existing = True
task.replace_existing_settings = True
task.automated = True
task.save = True
AT.import_asset_tasks([task])

pkg = "/Game/ColdSteelData/Icons/ue_desert_eagle_de50_sovereign_pyre"
tex = u.load_asset(pkg)
assert tex is not None, f"Failed to load imported catalog icon {pkg}"
tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
tex.set_editor_property("srgb", True)
tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
tex.set_editor_property("never_stream", True)
assert E.save_loaded_asset(tex, False)
u.log(f"CATALOG_ICON_IMPORTED_OK {pkg} {tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()}")

# Verify all 6 modular_outfits.json entries resolve cleanly to existing UE assets
outfits = json.loads(Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\modular_outfits.json").read_text(encoding="utf-8"))
expected = [
    "/Game/Weapons/DesertEagle/SovereignPyre_20261227/SK_DE50_SovereignPyre_Manny.SK_DE50_SovereignPyre_Manny",
    "/Game/Weapons/DesertEagle/SovereignPyre_20261227/SK_Dual_DE50_SovereignPyre_r.SK_Dual_DE50_SovereignPyre_r",
    "/Game/Weapons/DesertEagle/SovereignPyre_20261227/SK_Dual_DE50_SovereignPyre_l.SK_Dual_DE50_SovereignPyre_l",
]
hits = {k: 0 for k in expected}

def count_walk(obj):
    if isinstance(obj, dict):
        for k in expected:
            if k in obj:
                hits[k] += 1
        for v in obj.values():
            count_walk(v)
    elif isinstance(obj, list):
        for v in obj:
            count_walk(v)

count_walk(outfits)
for k, cnt in hits.items():
    assert cnt == 2, f"Expected 2 modular_outfits entries (male+female) for {k}, got {cnt}"
    obj_path = k.split(".")[0]
    assert E.does_asset_exist(obj_path), f"Missing UE asset referenced by modular_outfits: {obj_path}"

# Verify AlwaysCook entry
dg_ini = Path(r"D:\FPS3D\FPSGAME\Config\DefaultGame.ini").read_text(encoding="utf-8")
assert '/Game/Weapons/DesertEagle/SovereignPyre_20261227' in dg_ini, "Missing AlwaysCook path in DefaultGame.ini"

u.log(f"GAME_INTEGRATION_COLD_AUDIT_PASS outfits={hits} catalog_icon={pkg}")
