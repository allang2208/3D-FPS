"""Headless UE 5.8 asset builder & D3D12 QA renderer for:
  1) New ore material instances on SM_enhancement_stone (M_Ore_Tinted parent):
       - /Game/Items/Smelting/Ore/MI_leadOre      (Galena blue-grey metallic)
       - /Game/Items/Smelting/Ore/MI_sulfurOre    (Native crystalline brimstone yellow, waxy non-metal)
       - /Game/Items/Smelting/Ore/MI_tungstenOre  (Heavy dark charcoal-gunmetal wolframite metallic)
  2) Steam Workshop Outpost UI textures -> /Game/ColdSteelUI/OutpostUpgrades/*.uasset
  3) Offscreen D3D12 studio render comparing SM_enhancement_stone with iron_ore / gold_ore refs
     and the 3 new leadOre / sulfurOre / tungstenOre materials.
"""
import json
import os
from pathlib import Path
import unreal

AT = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary

ORE_PARENT_PATH = "/Game/Items/Smelting/M_Ore_Tinted"
ORE_DIR = "/Game/Items/Smelting/Ore"
ORE_MESH_PATH = "/Game/Items/EnhancementMaterials/enhancement_stone/SM_enhancement_stone"
OUTPOST_UI_DIR = "/Game/ColdSteelUI/OutpostUpgrades"
OUTPOST_FS_DIR = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelUI/OutpostUpgrades")
QA_DIR = Path(r"F:/FPSGAMEData/ArtReviews/ColdSteelUI/SteamWorkshopOutpost20261225")
RECEIPT_PATH = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/UI/SteamWorkshopOutpost20261225/ue5_import_receipt.json")

QA_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)


def make_ore_mi(name: str, parent, tint_rgb, metallic: float, roughness: float):
    full = f"{ORE_DIR}/{name}"
    if EAL.does_asset_exist(full):
        mi = EAL.load_asset(full)
    else:
        mi = AT.create_asset(name, ORE_DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", parent)
    MEL.set_material_instance_vector_parameter_value(
        mi, "Tint", unreal.LinearColor(tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0)
    )
    MEL.set_material_instance_scalar_parameter_value(mi, "Metallic", float(metallic))
    MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", float(roughness))
    MEL.update_material_instance(mi)
    EAL.save_asset(full, only_if_is_dirty=False)
    print(f"[ORE_MI] Saved {full} tint={tint_rgb} metallic={metallic} roughness={roughness}")
    return mi


def import_ui_textures():
    files = [
        "SteamWorkshopCamp.jpg",
        "steamworkshop_scale.png",
        "steamworkshop_ammo.png",
        "steamworkshop_components.png",
        "steamworkshop_ordnance.png",
    ]
    tasks = []
    for fn in files:
        src = str(OUTPOST_FS_DIR / fn)
        assert os.path.exists(src), f"Missing UI image: {src}"
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", src)
        task.set_editor_property("destination_path", OUTPOST_UI_DIR)
        task.set_editor_property("destination_name", Path(fn).stem)
        task.set_editor_property("automated", True)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("save", True)
        tasks.append(task)
    AT.import_asset_tasks(tasks)

    imported = []
    for fn in files:
        asset_path = f"{OUTPOST_UI_DIR}/{Path(fn).stem}"
        tex = EAL.load_asset(asset_path)
        assert tex is not None, f"Failed to import {asset_path}"
        tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("never_stream", True)
        EAL.save_asset(asset_path, only_if_is_dirty=False)
        imported.append({
            "asset": asset_path,
            "size": [tex.blueprint_get_size_x(), tex.blueprint_get_size_y()],
        })
        print(f"[UI_TEX] Saved {asset_path} ({tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()})")
    return imported


def inspect_ore_mesh(mesh):
    info = {
        "asset": ORE_MESH_PATH,
        "num_lods": mesh.get_num_lods(),
        "nanite_enabled": False,
    }
    try:
        ns = mesh.get_editor_property("nanite_settings")
        info["nanite_enabled"] = bool(ns.enabled)
    except Exception:
        pass
    try:
        info["lod0_tris"] = mesh.get_num_triangles(0)
    except Exception:
        pass
    print("[ORE_MESH]", info)
    return info


def render_ore_qa(ore_mesh):
    try:
        world = unreal.EditorLevelLibrary.new_level("/Game/Temp_OreQA_Transient")
        # Build clean studio lighting + dark slate floor
        actors = []
        floor = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.StaticMeshActor, unreal.Vector(0, 0, -40), unreal.Rotator(0, 0, 0)
        )
        plane = EAL.load_asset("/Engine/BasicShapes/Cube")
        floor.static_mesh_component.set_static_mesh(plane)
        floor.set_actor_scale3d(unreal.Vector(20, 20, 0.5))
        actors.append(floor)

        # Directional key light + soft fill + skylight
        key = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.DirectionalLight, unreal.Vector(0, 0, 300), unreal.Rotator(-42, -35, 0)
        )
        key.light_component.set_intensity(6.0)
        key.light_component.set_light_color(unreal.LinearColor(1.0, 0.96, 0.90, 1.0))
        actors.append(key)

        fill = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.PointLight, unreal.Vector(-120, -140, 110), unreal.Rotator(0, 0, 0)
        )
        fill.light_component.set_intensity(3500.0)
        fill.light_component.set_light_color(unreal.LinearColor(0.76, 0.86, 1.0, 1.0))
        fill.light_component.set_attenuation_radius(800.0)
        actors.append(fill)

        rim = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.PointLight, unreal.Vector(130, 140, 120), unreal.Rotator(0, 0, 0)
        )
        rim.light_component.set_intensity(4200.0)
        rim.light_component.set_light_color(unreal.LinearColor(1.0, 0.88, 0.72, 1.0))
        rim.light_component.set_attenuation_radius(800.0)
        actors.append(rim)

        # Spawn 5 ore specimens in a neat horizontal row:
        # [iron_ore (ref), gold_ore (ref), leadOre (NEW), sulfurOre (NEW), tungstenOre (NEW)]
        ore_specs = [
            ("iron_ore", -120.0),
            ("gold_ore", -60.0),
            ("leadOre", 0.0),
            ("sulfurOre", 60.0),
            ("tungstenOre", 120.0),
        ]
        bounds = ore_mesh.get_bounds()
        max_dim = max(1.0, 2.0 * max(bounds.box_extent.x, bounds.box_extent.y, bounds.box_extent.z))
        scale = 34.0 / max_dim

        for def_name, x_pos in ore_specs:
            a = unreal.EditorLevelLibrary.spawn_actor_from_class(
                unreal.StaticMeshActor, unreal.Vector(x_pos, 0.0, 12.0), unreal.Rotator(0, 25, 0)
            )
            smc = a.static_mesh_component
            smc.set_static_mesh(ore_mesh)
            smc.set_world_scale3d(unreal.Vector(scale, scale, scale))
            mi = EAL.load_asset(f"{ORE_DIR}/MI_{def_name}")
            if mi:
                smc.set_material(0, mi)
            actors.append(a)

        # Capture with SceneCapture2D -> RenderTarget2D -> PNG
        rt = unreal.RenderingLibrary.create_render_target2d(
            unreal.EditorLevelLibrary.get_editor_world(), 1280, 420,
            unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB
        )
        cap = unreal.EditorLevelLibrary.spawn_actor_from_class(
            unreal.SceneCapture2D, unreal.Vector(0.0, -255.0, 95.0), unreal.Rotator(-18.0, 90.0, 0.0)
        )
        cc = cap.capture_component2d
        cc.texture_target = rt
        cc.capture_source = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR
        cc.fov_angle = 44.0
        cc.capture_scene()

        out_png = str(QA_DIR / "ORE_MODELS_UE58_D3D12_RAW.png")
        unreal.RenderingLibrary.export_render_target(
            unreal.EditorLevelLibrary.get_editor_world(), rt, str(QA_DIR), "ORE_MODELS_UE58_D3D12_RAW.png"
        )
        print(f"[ORE_QA] Exported render to {out_png}")

        # Clean up transient map without saving
        EAL.delete_asset("/Game/Temp_OreQA_Transient")
        return True
    except Exception as exc:
        print(f"[ORE_QA] Warning: offscreen capture skipped ({exc})")
        return False


def main():
    m_ore = EAL.load_asset(ORE_PARENT_PATH)
    assert m_ore is not None, f"Missing parent material: {ORE_PARENT_PATH}"
    ore_mesh = EAL.load_asset(ORE_MESH_PATH)
    assert ore_mesh is not None, f"Missing ore mesh: {ORE_MESH_PATH}"

    # Verify M_Ore_Tinted parameter defaults & existing reference MIs
    for ref_name in ("MI_iron_ore", "MI_copper_ore", "MI_silver_ore", "MI_gold_ore", "MI_platinum_ore"):
        ref_mi = EAL.load_asset(f"{ORE_DIR}/{ref_name}")
        if ref_mi:
            t = MEL.get_material_instance_vector_parameter_value(ref_mi, "Tint")
            m = MEL.get_material_instance_scalar_parameter_value(ref_mi, "Metallic")
            r = MEL.get_material_instance_scalar_parameter_value(ref_mi, "Roughness")
            print(f"[REF_ORE] {ref_name}: Tint=({t.r:.2f},{t.g:.2f},{t.b:.2f}) Metallic={m:.2f} Roughness={r:.2f}")

    # Author the 3 new distinct ammunition ore Material Instances on M_Ore_Tinted:
    # 1) leadOre (铅矿石 · 方铅矿): cool blue-slate galena metallic cleavage facets
    # 2) sulfurOre (硫磺矿 · 自然硫): vivid canary brimstone yellow, waxy non-metallic mineral
    # 3) tungstenOre (钨矿石 · 黑钨矿): heavy deep charcoal-gunmetal high-metallic dense ore
    new_ores = {
        "MI_leadOre":     ((0.50, 0.54, 0.62), 0.72, 0.34),
        "MI_sulfurOre":   ((1.00, 0.87, 0.14), 0.02, 0.44),
        "MI_tungstenOre": ((0.22, 0.24, 0.29), 0.86, 0.38),
    }
    ore_receipt = []
    for mi_name, (tint, met, rough) in new_ores.items():
        make_ore_mi(mi_name, m_ore, tint, met, rough)
        ore_receipt.append({
            "asset": f"{ORE_DIR}/{mi_name}",
            "parent": ORE_PARENT_PATH,
            "mesh": ORE_MESH_PATH,
            "tint": list(tint),
            "metallic": met,
            "roughness": rough,
        })

    ui_receipt = import_ui_textures()
    mesh_info = inspect_ore_mesh(ore_mesh)
    qa_ok = render_ore_qa(ore_mesh)

    receipt = {
        "ores": ore_receipt,
        "ore_mesh": mesh_info,
        "ui_textures": ui_receipt,
        "d3d12_ore_qa_rendered": qa_ok,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("STEAMWORKSHOP_AND_ORES_UE5_OK")


if __name__ == "__main__":
    main()
