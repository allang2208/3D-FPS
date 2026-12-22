"""UE 5.8 Headless import: MI_AlchemyGreen MaterialInstanceConstant + alchemy_blueprint_green Texture2D."""
import json
import os
import unreal

PARENT_MAT = "/Game/Items/MagicScroll/Woven/M_WovenScroll"
MI_PKG_PATH = "/Game/Items/MagicScroll/Woven"
MI_NAME = "MI_AlchemyGreen"
MI_FULL = f"{MI_PKG_PATH}/{MI_NAME}"

ICON_PNG = r"d:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\WovenScroll\alchemy_blueprint_green.png"
ICON_DEST = "/Game/ColdSteelData/Icons/WovenScroll"
ICON_NAME = "alchemy_blueprint_green"
ICON_FULL = f"{ICON_DEST}/{ICON_NAME}"

# Exact linear CordColor matching build_green_scroll_icon.py (antique botanical hemp green)
CORD_COLOR = unreal.LinearColor(0.042, 0.255, 0.068, 1.0)


def create_or_update_mi():
    parent = unreal.EditorAssetLibrary.load_asset(PARENT_MAT)
    if not parent:
        raise RuntimeError(f"Missing parent material: {PARENT_MAT}")

    mi = unreal.EditorAssetLibrary.load_asset(MI_FULL) if unreal.EditorAssetLibrary.does_asset_exist(MI_FULL) else None
    if not mi:
        asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
        factory = unreal.MaterialInstanceConstantFactoryNew()
        mi = asset_tools.create_asset(MI_NAME, MI_PKG_PATH, unreal.MaterialInstanceConstant, factory)
        if not mi:
            raise RuntimeError(f"Failed to create MaterialInstanceConstant: {MI_FULL}")

    unreal.MaterialEditingLibrary.set_material_instance_parent(mi, parent)
    unreal.MaterialEditingLibrary.set_material_instance_vector_parameter_value(mi, "CordColor", CORD_COLOR)
    unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi, "Drawing", 1.0)
    unreal.MaterialEditingLibrary.update_material_instance(mi)
    ok = unreal.EditorAssetLibrary.save_asset(MI_FULL, only_if_is_dirty=False)
    if not ok:
        raise RuntimeError(f"Failed to save {MI_FULL}")
    unreal.log(f"[AlchemyBlueprint] Saved {MI_FULL}")
    return mi


def import_icon_texture():
    if not os.path.exists(ICON_PNG):
        raise RuntimeError(f"Missing PNG icon: {ICON_PNG}")

    task = unreal.AssetImportTask()
    task.filename = ICON_PNG
    task.destination_path = ICON_DEST
    task.destination_name = ICON_NAME
    task.replace_existing = True
    task.automated = True
    task.save = False

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = unreal.EditorAssetLibrary.load_asset(ICON_FULL)
    if not tex:
        raise RuntimeError(f"Failed to import texture: {ICON_FULL}")

    tex.set_editor_property("srgb", True)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
    tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
    ok = unreal.EditorAssetLibrary.save_asset(ICON_FULL, only_if_is_dirty=False)
    if not ok:
        raise RuntimeError(f"Failed to save {ICON_FULL}")
    unreal.log(f"[AlchemyBlueprint] Saved {ICON_FULL} ({tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()})")
    return tex


def main():
    mi = create_or_update_mi()
    tex = import_icon_texture()

    # Cold verification readback
    vp = {str(p.parameter_info.name): [round(p.parameter_value.r, 4), round(p.parameter_value.g, 4), round(p.parameter_value.b, 4), round(p.parameter_value.a, 4)] for p in mi.vector_parameter_values}
    sp = {str(p.parameter_info.name): round(p.parameter_value, 4) for p in mi.scalar_parameter_values}

    receipt = {
        "source_icon": r"F:\FPSGAMEData\ArtProduction\SourceAssets\Items\MagicScroll\20261221-AlchemyGreen\Icons\alchemy_blueprint_green.png",
        "live_icon": ICON_PNG,
        "saved": [
            f"{MI_FULL}.{MI_NAME}",
            f"{ICON_FULL}.{ICON_NAME}",
        ],
        "mi_parent": mi.parent.get_path_name() if mi.parent else None,
        "mi_vector_params": vp,
        "mi_scalar_params": sp,
        "icon_size": [tex.blueprint_get_size_x(), tex.blueprint_get_size_y()],
        "icon_srgb": bool(tex.srgb),
        "icon_never_stream": bool(tex.never_stream),
        "runtime_tested": False,
    }
    out_dir = r"F:\FPSGAMEData\ArtProduction\MagicScroll\20261221-AlchemyGreen"
    os.makedirs(out_dir, exist_ok=True)
    receipt_path = os.path.join(out_dir, "import.json")
    with open(receipt_path, "w", encoding="utf-8") as f:
        json.dump(receipt, f, indent=2, ensure_ascii=False)
    unreal.log("ALCHEMY_BLUEPRINT_UE_IMPORT_OK " + json.dumps(receipt, ensure_ascii=False))


if __name__ == "__main__":
    main()
