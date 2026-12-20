# -*- coding: utf-8 -*-
"""Headless UE 5.8 isolated-host script: import Pickaxe modular meshes, 2K PBR textures & SM6 materials,
probe exact SK_RusticPickaxe WPN_root bone scale/transform, and run independent-process readback.

Target package root: /Game/Items/ProductionTools/PickaxeMods20261220/
"""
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
ORIG_PICKAXE_SK = "/Game/Items/ProductionTools/RusticPickaxe20260919/SK_RusticPickaxe"
ORIG_PICKAXE_SM = "/Game/Items/ProductionTools/RusticPickaxe20260919/SM_RusticPickaxe"
STONE_HEAD_MI = "/Game/Items/ProductionTools/Enhance20260925/MI_ToolHead_Pick_Stone"

MODE = os.environ.get("PICKAXE_MOD_MODE", "author").strip().lower()
OUT_JSON = Path(os.environ.get(
    "PICKAXE_MOD_OUT",
    r"F:/FPSGAMEData/ArtProduction/OreVeinUpgrade20261204/PickaxeMods_20261220/staged_grips.json",
))

TEXTURE_PREFIXES = [
    "T_PickaxeGrip_Leather",
    "T_PickaxeGrip_Bronze",
    "T_PickaxeGrip_Linen",
    "T_PickaxeGrip_Braided",
    "T_PickaxeGrip_ForgedIron",
]

MATERIAL_SPECS = {
    "M_PickaxeGrip_Leather":    {"prefix": "T_PickaxeGrip_Leather",    "uv": (1.0, 1.0), "tint": None,               "ao_str": 0.45},
    "M_PickaxeGrip_Bronze":     {"prefix": "T_PickaxeGrip_Bronze",     "uv": (1.0, 1.0), "tint": None,               "ao_str": 0.35},
    "M_PickaxeGrip_Linen":      {"prefix": "T_PickaxeGrip_Linen",      "uv": (1.0, 1.0), "tint": None,               "ao_str": 0.45},
    "M_PickaxeGrip_Braided":    {"prefix": "T_PickaxeGrip_Braided",    "uv": (1.0, 1.0), "tint": None,               "ao_str": 0.50},
    "M_PickaxeGrip_ForgedIron": {"prefix": "T_PickaxeGrip_ForgedIron", "uv": (1.0, 1.0), "tint": None,               "ao_str": 0.35},
    "M_PickaxeGrip_Stitch":     {"prefix": "T_PickaxeGrip_Linen",      "uv": (2.0, 2.0), "tint": (1.65, 1.48, 1.12), "ao_str": 0.25},
    "M_PickaxeGrip_OchreBand":  {"prefix": "T_PickaxeGrip_Linen",      "uv": (1.5, 0.5), "tint": (0.82, 0.24, 0.08), "ao_str": 0.40},
}

MESH_NAMES = [
    "SM_Pickaxe_head_factory",
    "SM_Pickaxe_shaft_factory",
    "SM_Pickaxe_grip_factory",
    "SM_Pickaxe_grip_cushion_wrap",
    "SM_Pickaxe_grip_quick_hands",
    "SM_Pickaxe_grip_firm_hands",
]


def probe_sk_wpn_root() -> dict:
    """Measure exact WPN_root bone transform/scale inside UE's SK_RusticPickaxe and SM_RusticPickaxe bounds."""
    sk = u.load_asset(ORIG_PICKAXE_SK)
    sm = u.load_asset(ORIG_PICKAXE_SM)
    info: dict = {}
    if sm:
        b = sm.get_bounding_box()
        info["sm_rustic_pickaxe_bounds_cm"] = {
            "min": [round(float(b.min.x), 3), round(float(b.min.y), 3), round(float(b.min.z), 3)],
            "max": [round(float(b.max.x), 3), round(float(b.max.y), 3), round(float(b.max.z), 3)],
            "materials": [str(m.material_slot_name) for m in sm.get_editor_property("static_materials")],
        }
    if sk:
        info["sk_materials"] = [
            {
                "index": i,
                "slot": str(m.material_slot_name),
                "asset": m.material_interface.get_path_name() if m.material_interface else "",
            }
            for i, m in enumerate(sk.get_editor_property("materials"))
        ]
        # Spawn a transient SkeletalMeshActor to read exact RTS_Component WPN_root bone transform
        actor = u.EditorLevelLibrary.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0))
        comp = actor.skeletal_mesh_component
        comp.set_skeletal_mesh_asset(sk)
        t_comp = comp.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT)
        s_comp = t_comp.scale3d
        l_comp = t_comp.translation
        q_comp = t_comp.rotation
        info["wpn_root_component_space"] = {
            "loc_cm": [round(float(l_comp.x), 5), round(float(l_comp.y), 5), round(float(l_comp.z), 5)],
            "scale": [round(float(s_comp.x), 6), round(float(s_comp.y), 6), round(float(s_comp.z), 6)],
            "quat_xyzw": [round(float(q_comp.x), 6), round(float(q_comp.y), 6), round(float(q_comp.z), 6), round(float(q_comp.w), 6)],
        }
        t_root = comp.get_socket_transform("root", u.RelativeTransformSpace.RTS_COMPONENT)
        info["root_bone_scale"] = [round(float(t_root.scale3d.x), 6), round(float(t_root.scale3d.y), 6), round(float(t_root.scale3d.z), 6)]
        actor.destroy_actor()
    return info


def import_textures() -> dict[str, str]:
    tools = u.AssetToolsHelpers.get_asset_tools()
    eal = u.EditorAssetLibrary
    eal.make_directory(DEST_TEX)

    tasks = []
    imported_meta = []
    for prefix in TEXTURE_PREFIXES:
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
            imported_meta.append((name, suffix))

    tools.import_asset_tasks(tasks)
    paths: dict[str, str] = {}
    for name, suffix in imported_meta:
        asset_path = f"{DEST_TEX}/{name}"
        tex = u.load_asset(asset_path)
        if tex is None:
            raise RuntimeError(f"Texture failed to import: {asset_path}")
        if suffix == "BaseColor":
            tex.set_editor_property("srgb", True)
            tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        elif suffix == "Normal":
            tex.set_editor_property("srgb", False)
            tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
            # Authoring pipeline exports OpenGL (+Y) normals; flip green for DirectX (-Y) in UE5!
            tex.set_editor_property("flip_green_channel", True)
        elif suffix == "ORM":
            tex.set_editor_property("srgb", False)
            tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        if not eal.save_loaded_asset(tex, False):
            raise RuntimeError(f"Failed to save texture: {asset_path}")
        paths[name] = tex.get_path_name()
        u.log(f"[PickaxeMods] Saved texture {asset_path}")
    return paths


def create_materials() -> dict[str, str]:
    tools = u.AssetToolsHelpers.get_asset_tools()
    eal = u.EditorAssetLibrary
    mel = u.MaterialEditingLibrary
    eal.make_directory(DEST_MAT)

    created: dict[str, str] = {}
    for mat_name, spec in MATERIAL_SPECS.items():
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
        assert t_bc and t_nrm and t_orm, f"Missing textures for {mat_name}"

        uv_node = mel.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -700, 0)
        uv_node.set_editor_property("u_tiling", float(spec["uv"][0]))
        uv_node.set_editor_property("v_tiling", float(spec["uv"][1]))

        # BaseColor sampler (TC_DEFAULT -> SAMPLERTYPE_COLOR)
        s_bc = mel.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, -240)
        s_bc.texture = t_bc
        s_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
        mel.connect_material_expressions(uv_node, "", s_bc, "UVs")

        # ORM sampler (TC_MASKS -> SAMPLERTYPE_MASKS; direct R=AO, G=Roughness, B=Metallic)
        s_orm = mel.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, 60)
        s_orm.texture = t_orm
        s_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
        mel.connect_material_expressions(uv_node, "", s_orm, "UVs")

        # Normal sampler (TC_NORMALMAP -> SAMPLERTYPE_NORMAL)
        s_nrm = mel.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, 340)
        s_nrm.texture = t_nrm
        s_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
        mel.connect_material_expressions(uv_node, "", s_nrm, "UVs")

        # Subtle crevice AO bake into BaseColor (lerp(1.0, AO, ao_str) * BC)
        lerp_ao = mel.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -180, -80)
        lerp_ao.set_editor_property("const_a", 1.0)
        lerp_ao.set_editor_property("const_alpha", float(spec["ao_str"]))
        mel.connect_material_expressions(s_orm, "R", lerp_ao, "B")

        mul_ao = mel.create_material_expression(mat, u.MaterialExpressionMultiply, -20, -200)
        mel.connect_material_expressions(s_bc, "RGB", mul_ao, "A")
        mel.connect_material_expressions(lerp_ao, "", mul_ao, "B")

        color_out = mul_ao
        if spec["tint"] is not None:
            r, g, b = spec["tint"]
            tint_c = mel.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -180, -340)
            tint_c.set_editor_property("constant", u.LinearColor(float(r), float(g), float(b), 1.0))
            mul_tint = mel.create_material_expression(mat, u.MaterialExpressionMultiply, 120, -220)
            mel.connect_material_expressions(mul_ao, "", mul_tint, "A")
            mel.connect_material_expressions(tint_c, "", mul_tint, "B")
            color_out = mul_tint

        mel.connect_material_property(color_out, "", u.MaterialProperty.MP_BASE_COLOR)
        mel.connect_material_property(s_orm, "B", u.MaterialProperty.MP_METALLIC)
        mel.connect_material_property(s_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
        mel.connect_material_property(s_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
        mel.connect_material_property(s_nrm, "RGB", u.MaterialProperty.MP_NORMAL)

        mel.recompile_material(mat)
        if not eal.save_loaded_asset(mat, False):
            raise RuntimeError(f"Failed to save material: {asset_path}")
        created[mat_name] = mat.get_path_name()
        u.log(f"[PickaxeMods] Saved material {asset_path}")
    return created


def import_meshes(mat_paths: dict[str, str]) -> dict[str, dict]:
    tools = u.AssetToolsHelpers.get_asset_tools()
    eal = u.EditorAssetLibrary
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    eal.make_directory(DEST_ROOT)

    orig_wood_mat = u.load_asset(ORIG_PICKAXE_MAT)
    stone_head_mat = u.load_asset(STONE_HEAD_MI) or orig_wood_mat
    assert orig_wood_mat is not None, f"Missing original wood material: {ORIG_PICKAXE_MAT}"

    loaded_mats: dict[str, u.MaterialInterface] = {
        "Metal": stone_head_mat,
        "Wood": orig_wood_mat,
    }
    for m_name, m_path in mat_paths.items():
        loaded_mats[m_name] = u.load_asset(m_path)

    mesh_reports = {}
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

        # Assign exact materials by slot name (preserving 'Metal' and 'Wood' slot names for enhance swaps!)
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

        # Ensure Nanite off for 1P/attached weapon sub-parts; configure 3 crisp LODs + Full Precision UVs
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
        lod0_verts = int(sm_sub.get_number_verts(sm, 0))
        mesh_reports[mesh_name] = {
            "asset_path": sm.get_path_name(),
            "num_lods": int(sm_sub.get_lod_count(sm)),
            "lod0_verts": lod0_verts,
            "slots": bound_slots,
            "bounds_cm_min": [round(float(b.min.x), 3), round(float(b.min.y), 3), round(float(b.min.z), 3)],
            "bounds_cm_max": [round(float(b.max.x), 3), round(float(b.max.y), 3), round(float(b.max.z), 3)],
        }
        u.log(f"[PickaxeMods] Saved StaticMesh {asset_path} lods={mesh_reports[mesh_name]['num_lods']}")
    return mesh_reports


def author():
    sk_probe = probe_sk_wpn_root()
    tex_paths = import_textures()
    mat_paths = create_materials()
    mesh_reports = import_meshes(mat_paths)
    out = {
        "sk_probe": sk_probe,
        "textures": tex_paths,
        "materials": mat_paths,
        "meshes": mesh_reports,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    u.log(f"[PickaxeMods] Authoring complete -> {OUT_JSON}")


def readback():
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    checked = {"textures": {}, "materials": {}, "meshes": {}}

    for prefix in TEXTURE_PREFIXES:
        for suffix in ("BaseColor", "Normal", "ORM"):
            name = f"{prefix}_{suffix}"
            tex = u.load_asset(f"{DEST_TEX}/{name}")
            if tex is None:
                raise RuntimeError(f"Readback failed texture: {name}")
            checked["textures"][name] = {
                "size": [int(tex.blueprint_get_size_x()), int(tex.blueprint_get_size_y())],
                "srgb": bool(tex.get_editor_property("srgb")),
                "flip_green": bool(tex.get_editor_property("flip_green_channel")),
                "compression": str(tex.get_editor_property("compression_settings")),
            }
            assert checked["textures"][name]["size"] == [2048, 2048], f"Bad size on {name}"

    for mat_name in MATERIAL_SPECS:
        mat = u.load_asset(f"{DEST_MAT}/{mat_name}")
        if mat is None:
            raise RuntimeError(f"Readback failed material: {mat_name}")
        checked["materials"][mat_name] = mat.get_path_name()

    for mesh_name in MESH_NAMES:
        sm = u.load_asset(f"{DEST_ROOT}/{mesh_name}")
        if sm is None:
            raise RuntimeError(f"Readback failed StaticMesh: {mesh_name}")
        b = sm.get_bounding_box()
        slots = [
            {
                "slot": str(s.material_slot_name),
                "mat": s.material_interface.get_path_name() if s.material_interface else "",
            }
            for s in sm.get_editor_property("static_materials")
        ]
        assert all(s["mat"] and "WorldGridMaterial" not in s["mat"] for s in slots), f"Bad/WorldGrid material slot on {mesh_name}: {slots}"
        lods = int(sm_sub.get_lod_count(sm))
        verts0 = int(sm_sub.get_number_verts(sm, 0))
        assert lods == 3, f"Expected 3 LODs on {mesh_name}, got {lods}"
        assert verts0 > 0, f"Zero verts on {mesh_name}"
        if mesh_name == "SM_Pickaxe_head_factory":
            assert any(s["slot"] == "Metal" for s in slots), "SM_Pickaxe_head_factory missing 'Metal' slot!"
        checked["meshes"][mesh_name] = {
            "path": sm.get_path_name(),
            "lods": lods,
            "verts_lod0": verts0,
            "slots": slots,
            "bounds_cm_min": [round(float(b.min.x), 3), round(float(b.min.y), 3), round(float(b.min.z), 3)],
            "bounds_cm_max": [round(float(b.max.x), 3), round(float(b.max.y), 3), round(float(b.max.z), 3)],
        }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(checked, ensure_ascii=False, indent=2), encoding="utf-8")
    u.log(f"[PickaxeMods] Independent readback PASS -> {OUT_JSON}")


if __name__ == "__main__":
    if MODE == "readback":
        readback()
    else:
        author()
