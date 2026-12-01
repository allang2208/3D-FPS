"""Headless UE5 importer for Female Face Customizer preset portrait UI textures (256x304, 01..16).
Imports into AuthorHost under /Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/UI/.
"""

import os
import pathlib
import unreal

SRC_DIR = pathlib.Path("F:/FPSGAMEData/ArtProduction/FemaleFaceCustomizer20261130/UI_Presets")
DST_PATH = "/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/UI"
START_IDX = int(os.environ.get("IMPORT_START", "1"))
END_IDX = int(os.environ.get("IMPORT_END", "16"))

atools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary

tasks = []
for idx in range(START_IDX, END_IDX + 1):
    name = f"T_FFC_Preset_{idx:02d}"
    png = SRC_DIR / f"{name}.png"
    if not png.exists():
        raise FileNotFoundError(f"Missing portrait source: {png}")
    t = unreal.AssetImportTask()
    t.filename = str(png)
    t.destination_path = DST_PATH
    t.destination_name = name
    t.replace_existing = True
    t.automated = True
    t.save = False
    tasks.append(t)

atools.import_asset_tasks(tasks)

saved = 0
for idx in range(START_IDX, END_IDX + 1):
    pkg = f"{DST_PATH}/T_FFC_Preset_{idx:02d}"
    tex = unreal.load_asset(pkg)
    if not tex:
        raise RuntimeError(f"Failed to load imported texture: {pkg}")
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("never_stream", True)
    tex.set_editor_property("srgb", True)
    try:
        tex.set_editor_property("asset_import_data", None)
    except Exception:
        pass
    eal.save_asset(pkg, only_if_is_dirty=False)
    saved += 1

unreal.log(f"FFC_UI_PORTRAITS_IMPORTED: range={START_IDX:02d}..{END_IDX:02d} count={saved}")
