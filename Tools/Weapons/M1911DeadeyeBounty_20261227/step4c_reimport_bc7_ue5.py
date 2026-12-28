"""Step 4c: Fast targeted UE 5.8 re-import of the 3 BC textures with TC_BC7 (eliminating 4x4 DXT1 blocks
on smooth 18K gold + updating calibrated Colt charcoal-royal-blue) + updated dual-format ColdSteel icons.
"""
from pathlib import Path
import unreal as u

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227")
TEX_SRC = PROD / "Textures_4K_R3"
ICON_SRC = PROD / "Model_R3" / "IconsOut"
PKG_TEX = "/Game/Weapons/M1911/DeadeyeBounty_20261227/Textures"
E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()


def reimport(src: Path, dest_dir: str, name: str, is_ui: bool):
    assert src.is_file(), src
    t = u.AssetImportTask()
    t.set_editor_property("filename", str(src)); t.set_editor_property("destination_path", dest_dir)
    t.set_editor_property("destination_name", name); t.set_editor_property("replace_existing", True)
    t.set_editor_property("automated", True); t.set_editor_property("save", False)
    AT.import_asset_tasks([t])
    tex = u.load_asset(f"{dest_dir}/{name}")
    assert isinstance(tex, u.Texture2D), name
    if is_ui:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        tex.set_editor_property("never_stream", True)
    else:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
        tex.set_editor_property("never_stream", False)
    assert E.save_loaded_asset(tex, False)
    u.log(f"N9DE_BC7_SAVED {dest_dir}/{name}")


for s in ("Crown", "Chassis", "Ivory"):
    reimport(TEX_SRC / f"T_N9DE_{s}_BC.png", PKG_TEX, f"T_N9DE_{s}_BC", is_ui=False)

ICON_STEM = "ue_m1911_receiver_m1911_deadeye_bounty"
reimport(ICON_SRC / f"{ICON_STEM}.png", "/Game/ColdSteelData/AttachmentIcons20260913", ICON_STEM, is_ui=True)
reimport(ICON_SRC / "FramedFirearms" / f"{ICON_STEM}.png", "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms", ICON_STEM, is_ui=True)
u.log("STEP4C_BC7_REIMPORT_DONE")
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    u.SystemLibrary.quit_editor()
