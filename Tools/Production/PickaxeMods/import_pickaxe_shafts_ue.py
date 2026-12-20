# -*- coding: utf-8 -*-
"""Headless UE 5.8 isolated-host script: import Phase 2 Pickaxe modular shafts (9 wood textures,
3 SM6 UV1 wood materials, 3 new shaft StaticMeshes + 4 updated UV1/ShaftWood grip StaticMeshes)
and perform independent-process readback verification."""
from __future__ import annotations

import json
import os
from pathlib import Path

import unreal as u

SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/PickaxeMods20261220")
TEX_SRC_DIR = SRC_ROOT / "Textures"
FBX_SRC_DIR = SRC_ROOT / "Export"

DEST_ROOT = "/Game/Items/ProductionTools/PickaxeMods20261220"
DEST_TEX = f"{DEST_ROOT}/Textures"
DEST_MAT = f"{DEST_ROOT}/Materials"
ORIG_PICKAXE_MAT = "/Game/Items/ProductionTools/RusticPickaxe20260919/M_RusticPickaxe"

MODE = os.environ.get("PICKAXE_SHAFT_MODE", "author").strip().lower()
OUT_JSON = Path(os.environ.get(
    "PICKAXE_SHAFT_OUT",
    r"F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/PickaxeMods_20261220/staged_shafts.json",
))

NEW_TEX_PREFIXES = [
    "T_PickaxeShaft_Walnut",
    "T_PickaxeShaft_Ash",
    "T_PickaxeShaft_Ironwood",
]

NEW_MAT_SPECS = {
    "M_PickaxeShaft_Walnut":   {"prefix": "T_PickaxeShaft_Walnut",   "ao_str": 0.40},
    "M_PickaxeShaft_Ash":      {"prefix": "T_PickaxeShaft_Ash",      "ao_str": 0.35},
    "M_PickaxeShaft_Ironwood": {"prefix": "T_PickaxeShaft_Ironwood", "ao_str": 0.45},
}

EXISTING_MAT_NAMES = [
    "M_PickaxeGrip_Leather",
    "M_PickaxeGrip_Bronze",
    "M_PickaxeGrip_Linen",
    "M_PickaxeGrip_Braided",
    "M_PickaxeGrip_ForgedIron",
    "M_PickaxeGrip_Stitch",
    "M_PickaxeGrip_OchreBand",
]

MESH_NAMES = [
    "SM_Pickaxe_shaft_long_haft",
    "SM_Pickaxe_shaft_ash_haft",
    "SM_Pickaxe_shaft_ironbound_haft",
    "SM_Pickaxe_grip_factory",
    "SM_Pickaxe_grip_cushion_wrap",
    "SM_Pickaxe_grip_quick_hands",
    "SM_Pickaxe_grip_firm_hands",
]


def import_textures() -> dict[str, str]:
    tools = u.AssetToolsHelpers.get_asset_tools()
    eal = u.EditorAssetLibrary
    eal.make_directory(DEST_TEX)

    tasks = []
    meta = []
    for prefix in NEW_TEX_PREFIXES:
        for suffix in ("BaseColor", "Normal", "ORM"):
            name = f"{prefix}_{suffix}"
            src_png = TEX_SRC_DIR / f"{name}.png"
            if not src_png.exists():
                raise FileNotFoundError(f"Missing texture source: {src_png}")
            task = u.AssetImportTask()
            task.filename = str(src_png)
            task.destination_path = DEST_TEX
            task.destination_name = name
            task.automated = True
            task.replace_existing = True
            task.save = False
            tasks.append(task)
            meta.append((name, suffix))

    tools.import_asset_tasks(tasks)
    paths = {}
    for name, suffix in meta:
        asset_path = f"{DEST_TEX}/{name}"
        tex = u.load_asset(asset_path)
        if tex is None:
            raise RuntimeError(f"Failed texture import: {asset_path}")
        if suffix == "BaseColor":
            tex.set_editor_property("srgb", True)
            tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        elif suffix == "Normal":
            tex.set_editor_property("srgb", False)
            tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property("flip_green_channel", True)
        elif suffix == "ORM":
            tex.set_editor_property("srgb", False)
            tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        if not eal.save_loaded_asset(tex, False):
            raise RuntimeError(f"Failed to save texture: {asset_path}")
        paths[name] = tex.get_path_name()
    return paths


def create_materials() -> dict[str, str]:
    tools = u.AssetToolsHelpers.get_asset_tools()
    eal = u.EditorAssetLibrary
    mel = u.MaterialEditingLibrary
    eal.make_directory(DEST_MAT)

    created = {}
    for mat_name, spec in NEW_MAT_SPECS.items():
        asset_path = f"{DEST_MAT}/{mat_name}"
        if eal.does_asset_exist(asset_path):
            eal.delete_asset(asset_path)
        mat = tools.create_asset(mat_name, DEST_MAT, u.Material, u.MaterialFactoryNew())
        if mat is None:
            raise RuntimeError(f"Failed to create material: {asset_path}")

        prefix = spec["prefix"]
        t_bc = u.load_asset(f"{DEST_TEX}/{prefix}_BaseColor")
        t_nrm = u.load_asset(f"{DEST_TEX}/{prefix}_Normal")
        t_orm = u.load_asset(f"{DEST_TEX}/{prefix}_ORM")
        assert t_bc and t_nrm and t_orm

        # Sample UV1 (UVMap_Shaft) so wood grain runs straight & continuously across shaft + all 4 grips!
        uv_node = mel.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -700, 0)
        uv_node.set_editor_property("coordinate_index", 1)
        uv_node.set_editor_property("u_tiling", 1.0)
        uv_node.set_editor_property("v_tiling", 1.0)

        s_bc = mel.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, -240)
        s_bc.texture = t_bc
        s_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
        mel.connect_material_expressions(uv_node, "", s_bc, "UVs")

        s_orm = mel.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, 60)
        s_orm.texture = t_orm
        s_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
        mel.connect_material_expressions(uv_node, "", s_orm, "UVs")

        s_nrm = mel.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, 340)
        s_nrm.texture = t_nrm
        s_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_expressions(uv_node, "", s_nrm, "UVs")

        lerp_ao = mel.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -180, -80)
        lerp_ao.set_editor_property("const_a", 1.0)
        lerp_ao.set_editor_property("const_alpha", float(spec["ao_str"]))
        mel.connect_material_expressions(s_orm, "R", lerp_ao, "B")

        mul_ao = mel.create_material_expression(mat, u.MaterialExpressionMultiply, -20, -200)
        mel.connect_material_expressions(s_bc, "RGB", mul_ao, "A")
        mel.connect_material_expressions(lerp_ao, "", mul_ao, "B")

        mel.connect_material_property(mul_ao, "", u.MaterialProperty.MP_BASE_COLOR)
        mel.connect_material_property(s_orm, "B", u.MaterialProperty.MP_METALLIC)
        mel.connect_material_property(s_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
        mel.connect_material_property(s_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
        mel.connect_material_property(s_nrm, "RGB", u.MaterialProperty.MP_NORMAL)

        mel.recompile_material(mat)
        if not eal.save_loaded_asset(mat, False):
            raise RuntimeError(f"Failed to save material: {asset_path}")
        created[mat_name] = mat.get_path_name()
    return created


def import_meshes(new_mat_paths: dict[str, str]) -> dict[str, dict]:
    tools = u.AssetToolsHelpers.get_asset_tools()
    eal = u.EditorAssetLibrary
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    eal.make_directory(DEST_ROOT)

    orig_wood = u.load_asset(ORIG_PICKAXE_MAT)
    assert orig_wood is not None
    loaded_mats: dict[str, u.MaterialInterface] = {
        "Wood": orig_wood,
        "ShaftWood": orig_wood,
    }
    for m_name in EXISTING_MAT_NAMES:
        m = u.load_asset(f"{DEST_MAT}/{m_name}")
        assert m is not None, f"Missing existing Phase 1 material: {m_name}"
        loaded_mats[m_name] = m
    for m_name, m_path in new_mat_paths.items():
        loaded_mats[m_name] = u.load_asset(m_path)

    reports = {}
    for mesh_name in MESH_NAMES:
        src_fbx = FBX_SRC_DIR / f"{mesh_name}.fbx"
        if not src_fbx.exists():
            raise FileNotFoundError(f"Missing FBX: {src_fbx}")

        opts = u.FbxImportUI()
        opts.import_mesh = True
        opts.import_as_skeletal = False
        opts.import_materials = False
        opts.import_textures = False
        opts.import_animations = False
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        sm_data = opts.static_mesh_import_data
        sm_data.combine_meshes = True
        sm_data.auto_generate_collision = False
        sm_data.build_nanite = False
        sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        sm_data.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE
        sm_data.import_uniform_scale = 1.0

        task = u.AssetImportTask()
        task.filename = str(src_fbx)
        task.destination_path = DEST_ROOT
        task.destination_name = mesh_name
        task.automated = True
        task.replace_existing = True
        task.save = False
        task.options = opts

        tools.import_asset_tasks([task])
        asset_path = f"{DEST_ROOT}/{mesh_name}"
        sm = u.load_asset(asset_path)
        if sm is None:
            raise RuntimeError(f"Failed to import StaticMesh: {asset_path}")

        sm.modify()
        static_mats = list(sm.get_editor_property("static_materials"))
        bound_slots = []
        for idx, slot in enumerate(static_mats):
            sname = str(slot.material_slot_name)
            clean_name = sname.split(".")[0]
            target_mat = loaded_mats.get(sname) or loaded_mats.get(clean_name)
            if target_mat is None:
                raise RuntimeError(f"{mesh_name} slot[{idx}] '{sname}' has no matching material!")
            slot.set_editor_property("material_interface", target_mat)
            slot.set_editor_property("material_slot_name", u.Name(clean_name))
            static_mats[idx] = slot
            sm.set_material(idx, target_mat)
            bound_slots.append({"index": idx, "slot": clean_name, "material": target_mat.get_path_name()})
        sm.set_editor_property("static_materials", static_mats)

        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", ns)

        lod_opts = u.StaticMeshReductionOptions()
        lod_opts.auto_compute_lod_screen_size = False
        lod_opts.reduction_settings = [
            u.StaticMeshReductionSettings(percent_triangles=1.0, screen_size=1.0),
            u.StaticMeshReductionSettings(percent_triangles=0.45, screen_size=0.35),
            u.StaticMeshReductionSettings(percent_triangles=0.18, screen_size=0.12),
        ]
        lod_count = int(sm_sub.set_lods(sm, lod_opts))
        if lod_count != 3:
            raise RuntimeError(f"Expected 3 LODs on {mesh_name}, got {lod_count}")
        for li in range(lod_count):
            bs = sm_sub.get_lod_build_settings(sm, li)
            bs.set_editor_property("use_full_precision_u_vs", True)
            sm_sub.set_lod_build_settings(sm, li, bs)

        if not eal.save_loaded_asset(sm, False):
            raise RuntimeError(f"Failed to save StaticMesh: {asset_path}")

        b = sm.get_bounding_box()
        reports[mesh_name] = {
            "asset_path": sm.get_path_name(),
            "num_lods": int(sm_sub.get_lod_count(sm)),
            "lod0_verts": int(sm_sub.get_number_verts(sm, 0)),
            "uv_channels": int(sm_sub.get_num_uv_channels(sm, 0)),
            "slots": bound_slots,
            "bounds_cm_min": [round(float(b.min.x), 3), round(float(b.min.y), 3), round(float(b.min.z), 3)],
            "bounds_cm_max": [round(float(b.max.x), 3), round(float(b.max.y), 3), round(float(b.max.z), 3)],
        }
    return reports


def author():
    tex_paths = import_textures()
    mat_paths = create_materials()
    mesh_reports = import_meshes(mat_paths)
    out = {"textures": tex_paths, "materials": mat_paths, "meshes": mesh_reports}
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")


def readback():
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    checked = {"textures": {}, "materials": {}, "meshes": {}}

    for prefix in NEW_TEX_PREFIXES:
        for suffix in ("BaseColor", "Normal", "ORM"):
            name = f"{prefix}_{suffix}"
            tex = u.load_asset(f"{DEST_TEX}/{name}")
            assert tex is not None, f"Missing texture {name}"
            sz = [int(tex.blueprint_get_size_x()), int(tex.blueprint_get_size_y())]
            assert sz == [2048, 2048], f"Bad size on {name}: {sz}"
            checked["textures"][name] = {
                "size": sz,
                "srgb": bool(tex.get_editor_property("srgb")),
                "flip_green": bool(tex.get_editor_property("flip_green_channel")),
            }

    for mat_name in NEW_MAT_SPECS:
        mat = u.load_asset(f"{DEST_MAT}/{mat_name}")
        assert mat is not None, f"Missing material {mat_name}"
        checked["materials"][mat_name] = mat.get_path_name()

    for mesh_name in MESH_NAMES:
        sm = u.load_asset(f"{DEST_ROOT}/{mesh_name}")
        assert sm is not None, f"Missing StaticMesh {mesh_name}"
        slots = [
            {"slot": str(s.material_slot_name), "mat": s.material_interface.get_path_name() if s.material_interface else ""}
            for s in sm.get_editor_property("static_materials")
        ]
        assert all(s["mat"] and "WorldGridMaterial" not in s["mat"] for s in slots), f"Bad slot on {mesh_name}: {slots}"
        lods = int(sm_sub.get_lod_count(sm))
        uvs = int(sm_sub.get_num_uv_channels(sm, 0))
        assert lods == 3, f"Expected 3 LODs on {mesh_name}, got {lods}"
        assert uvs >= 2, f"Expected >=2 UV channels (UV0+UV1) on {mesh_name}, got {uvs}"
        if "_grip_" in mesh_name:
            assert any(s["slot"] == "ShaftWood" for s in slots), f"Missing ShaftWood slot on {mesh_name}: {slots}"
        b = sm.get_bounding_box()
        checked["meshes"][mesh_name] = {
            "path": sm.get_path_name(),
            "lods": lods,
            "uv_channels": uvs,
            "verts_lod0": int(sm_sub.get_number_verts(sm, 0)),
            "slots": slots,
            "bounds_cm_min": [round(float(b.min.x), 3), round(float(b.min.y), 3), round(float(b.min.z), 3)],
            "bounds_cm_max": [round(float(b.max.x), 3), round(float(b.max.y), 3), round(float(b.max.z), 3)],
        }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(checked, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    if MODE == "readback":
        readback()
    else:
        author()
