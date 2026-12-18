"""Publish the three V10 UI images without touching the skill icon or any other body."""
from pathlib import Path
import json
import shutil
import unreal as u

PROJECT = Path(__file__).resolve().parents[2]
BATCH = Path("F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V10_Molten_20261215")
DATA = PROJECT / "Content" / "ColdSteelData"
ATTACH = "ue_hk416_receiver_hk416_heavy_hydraulic_system.png"
CATALOG = "ue_hk416_hk416_heavy_hydraulic_system.png"
images = [Path("AttachmentIcons20260913")/ATTACH,
          Path("AttachmentIcons20260913/FramedFirearms")/ATTACH, Path("Icons")/CATALOG]
library = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
saved = []
for rel in images:
    output = DATA / rel
    if rel.name == CATALOG:
        shutil.copy2(BATCH / "IconsRaw" / CATALOG, output)
    folder = "/Game/ColdSteelData/" + rel.parent.as_posix()
    task = u.AssetImportTask()
    task.filename = str(output)
    task.destination_path = folder
    task.destination_name = output.stem
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])
    tex = next(o for o in task.get_objects() if isinstance(o, u.Texture2D))
    tex.srgb = True
    tex.compression_settings = u.TextureCompressionSettings.TC_EDITOR_ICON
    tex.lod_group = u.TextureGroup.TEXTUREGROUP_UI
    tex.mip_gen_settings = u.TextureMipGenSettings.TMGS_NO_MIPMAPS
    library.set_metadata_tag(tex, "HeavyHydraulicRev", "V10_Molten_20261215")
    if not library.save_loaded_asset(tex, False):
        raise RuntimeError("Could not save " + str(rel))
    saved.append(tex.get_path_name())
    u.log("HH_ICON_SAVED " + saved[-1])
(BATCH / "ui_receipt.json").write_text(json.dumps(saved, indent=2), encoding="utf-8")
