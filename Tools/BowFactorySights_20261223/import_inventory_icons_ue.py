"""Import refreshed inventory icon PNGs (bow_dark, bow_woodsteel, bow_frontier_compound) as UE UI Texture2Ds."""
import json
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
ICON_FS = ROOT / r"Content\ColdSteelData\Icons"
ICON_UE = "/Game/ColdSteelData/Icons"
WORK_DIR = ROOT / r"Work\BowFactorySights_20261223"

AT = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

def main():
    saved = {}
    for name in ("bow_dark", "bow_woodsteel", "bow_frontier_compound"):
        png = ICON_FS / f"{name}.png"
        assert png.exists(), f"Missing captured inventory icon PNG: {png}"
        task = u.AssetImportTask()
        task.filename = str(png)
        task.destination_path = ICON_UE
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        AT.import_asset_tasks([task])

        tex = u.load_asset(f"{ICON_UE}/{name}")
        assert tex is not None, f"Failed to load {ICON_UE}/{name}"
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        tex.set_editor_property("srgb", True)
        assert EAL.save_loaded_asset(tex, False), f"Failed to save {ICON_UE}/{name}"
        saved[name] = tex.get_path_name()
        print(f"INV_ICON_IMPORT_OK {name} -> {saved[name]}")

    (WORK_DIR / "inventory_icons_receipt.json").write_text(json.dumps(saved, indent=2), encoding="utf8")
    print("INV_ICONS_IMPORT_COMPLETE")

if __name__ == "__main__":
    main()
