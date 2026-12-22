"""Fast targeted UE 5.8 headless importer for the 2 new 《炼金手记》 V2 plates:
  - /Game/Building/AlchemyManual20261221/Textures/T_AlchIllust_sunken_spring_iris  (512x512 RGBA lossless)
  - /Game/Building/AlchemyManual20261221/Textures/T_AlchPotion_calming_incense_oil (512x1024 RGBA lossless)
Uses the exact same Sharpen3 + Trilinear + TC_EDITOR_ICON + never_stream=True spec as import_alchemy_manual_ue.py!
"""
from pathlib import Path
import unreal as u

TEX_DIR = Path(r"F:/FPSGAMEData/ArtProduction/AlchemyManual20261221/Textures")
DEST    = "/Game/Building/AlchemyManual20261221/Textures"
A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary

for name in ("T_AlchIllust_sunken_spring_iris", "T_AlchPotion_calming_incense_oil"):
    fp = TEX_DIR / f"{name}.png"
    if not fp.exists():
        raise FileNotFoundError(f"Missing texture: {fp}")
    task = u.AssetImportTask()
    task.filename = str(fp)
    task.destination_path = DEST
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])
    tex = u.load_asset(f"{DEST}/{name}")
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Failed importing {name}")
    tex.set_editor_property("srgb", True)
    tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD)
    tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN3)
    tex.set_editor_property("filter", u.TextureFilter.TF_TRILINEAR)
    tex.set_editor_property("never_stream", True)
    tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
    if not E.save_loaded_asset(tex, False):
        raise RuntimeError(f"Save failed: {name}")
    u.log(f"[CalmingManualPlates] IMPORTED {tex.get_path_name()}")

u.log("CALMING_MANUAL_UE_IMPORT_OK=1 count=2")
