"""Import all 21 newly composited 512x512 RGBA staff & attachment icons into /Game/Weapons/ApprenticeStaff20260927/Icons/."""
from __future__ import annotations

from pathlib import Path
import unreal as u

ICONS_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaff20261204\Export\Icons")
DEST = "/Game/Weapons/ApprenticeStaff20260927/Icons"

AT = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary
EAL.make_directory(DEST)

pngs = sorted(ICONS_DIR.glob("T_*.png"))
if len(pngs) < 21:
    raise RuntimeError(f"Expected 21 icon PNGs in {ICONS_DIR}, found {len(pngs)}")

count = 0
for png in pngs:
    name = png.stem
    task = u.AssetImportTask()
    task.set_editor_property("filename", str(png))
    task.set_editor_property("destination_path", DEST)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", False)
    AT.import_asset_tasks([task])
    tex = u.load_asset(f"{DEST}/{name}")
    if not tex:
        raise RuntimeError(f"Failed importing icon {name}")
    tex.set_editor_property("srgb", True)
    tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
    tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("never_stream", True)
    tex.set_editor_property("max_texture_size", 512)
    if not EAL.save_loaded_asset(tex, False):
        raise RuntimeError(f"Failed saving icon {name}")
    count += 1
    print(f"ICON_IMPORTED {name}", flush=True)

print(f"STAFF_ICONS_IMPORT_OK count={count}", flush=True)
