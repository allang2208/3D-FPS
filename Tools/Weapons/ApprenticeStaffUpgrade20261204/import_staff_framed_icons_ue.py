"""Import all 27 standard framed neutral-grayscale Apprentice Staff modification icons into UE 5.8.

Strictly follows skills/_shared/ue5-weapon-workflow/references/attachment-icons.md:
  - Imports all 27 active 5-slot keys into /Game/ColdSteelData/AttachmentIcons20260913/<runtime_key>
  - Syncs all 17 option keys into /Game/Weapons/ApprenticeStaff20260927/Icons/T_<option_id>
  - NEVER touches T_ApprenticeStaff (official 256x1024 equipment-bar icon)
  - Enforces TEXTUREGROUP_UI, TC_EDITOR_ICON, sRGB=True, never_stream=True, TMGS_NO_MIPMAPS, max_texture_size=1024
  - Writes receipt JSON to F:/FPSGAMEData/ArtProduction/ApprenticeStaff/FramedIcons20261205/ue_import_receipt.json
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

MANIFEST_PATH = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaffFramedIcons20261205\deploy_manifest.json")
RECEIPT_PATH = Path(r"F:\FPSGAMEData\ArtProduction\ApprenticeStaff\FramedIcons20261205\ue_import_receipt.json")
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)

DEST_ATTACH = "/Game/ColdSteelData/AttachmentIcons20260913"
DEST_STAFF = "/Game/Weapons/ApprenticeStaff20260927/Icons"

AT = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary


def import_ui_icon(png_path: Path, dest_dir: str, asset_name: str) -> dict:
    if asset_name == "T_ApprenticeStaff":
        raise RuntimeError("Safety block: NEVER overwrite official equipment-bar icon T_ApprenticeStaff!")
    if not png_path.is_file():
        raise RuntimeError(f"Missing master PNG: {png_path}")

    EAL.make_directory(dest_dir)
    task = u.AssetImportTask()
    task.set_editor_property("filename", str(png_path))
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", asset_name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", False)
    AT.import_asset_tasks([task])

    obj_path = f"{dest_dir}/{asset_name}"
    tex = u.load_asset(obj_path)
    if not tex:
        raise RuntimeError(f"Failed loading imported Texture2D: {obj_path}")

    tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    tex.set_editor_property("srgb", True)
    tex.set_editor_property("never_stream", True)
    tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("max_texture_size", 1024)

    if not EAL.save_loaded_asset(tex, False):
        raise RuntimeError(f"Failed saving Texture2D: {obj_path}")

    rec = {
        "object_path": obj_path,
        "source_png": str(png_path),
        "size": [int(tex.blueprint_get_size_x()), int(tex.blueprint_get_size_y())],
        "lod_group": str(tex.get_editor_property("lod_group")),
        "compression_settings": str(tex.get_editor_property("compression_settings")),
        "srgb": bool(tex.get_editor_property("srgb")),
        "never_stream": bool(tex.get_editor_property("never_stream")),
        "mip_gen_settings": str(tex.get_editor_property("mip_gen_settings")),
        "max_texture_size": int(tex.get_editor_property("max_texture_size")),
    }
    print(f"UE_ICON_IMPORTED {obj_path} {rec['size'][0]}x{rec['size'][1]}", flush=True)
    return rec


def main():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    bindings = manifest["bindings"]
    if len(bindings) != 27:
        raise RuntimeError(f"Expected 27 bindings in deploy_manifest.json, got {len(bindings)}")

    attach_recs = []
    staff_recs = []
    for entry in bindings:
        png_path = Path(entry["master_png"])
        runtime_key = entry["runtime_key"]
        attach_recs.append(import_ui_icon(png_path, DEST_ATTACH, runtime_key))

        staff_name = entry.get("staff_icon_uasset")
        if staff_name:
            staff_recs.append(import_ui_icon(png_path, DEST_STAFF, staff_name))

    receipt = {
        "batch": manifest["batch"],
        "attachment_icons_count": len(attach_recs),
        "staff_option_icons_count": len(staff_recs),
        "total_uassets_imported": len(attach_recs) + len(staff_recs),
        "attachment_icons": attach_recs,
        "staff_option_icons": staff_recs,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"STAFF_FRAMED_ICONS_UE_IMPORT_DONE attach={len(attach_recs)} staff={len(staff_recs)} total={len(attach_recs)+len(staff_recs)}",
        flush=True,
    )


if __name__ == "__main__":
    main()
