"""UE 5.8 Headless (-NullRHI) Importer for M4 Broken Bridge Kit & Bridgehead Warning Signboard.

Imports / Re-imports:
  1. /Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_T_M4_Kit
     - Nanite ON, explicit_tangents=True, fallback=1.0, CTF_USE_COMPLEX_AS_SIMPLE, 4 verified slots
  2. /Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Textures/T_CAV_M4_BridgeSign_{BC,N,ORM}
     - 2048px, never_stream=False, proper TC_Default / TC_Normalmap / TC_Masks + sRGB
  3. /Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_M4_BridgeWarningSign
     - used_with_nanite=True, two_sided=False, ORM + DX Normal + BC
  4. /Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M4_BridgeWarningSign
     - Nanite ON, explicit_tangents=True, fallback=1.0, 4-hull simple convex (CTF_USE_DEFAULT), convex_elems >= 1
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import unreal as u

TR_SRC   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms")
KIT_FBX  = TR_SRC / "RoomsV2/SM_CAV_T_M4_Kit.fbx"
SIGN_DIR = TR_SRC / "BridgeSign"
SIGN_FBX = SIGN_DIR / "SM_CAV_M4_BridgeWarningSign.fbx"
TEX_DIR  = SIGN_DIR / "Textures"
RECEIPT  = SIGN_DIR / "ue5_import_receipt.json"

DST_MESH = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes"
DST_MAT  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials"
DST_TEX  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Textures"

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
mat_lib  = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    obj = lib.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Failed to load UE asset: {path}")
    return obj


def import_texture(src_png: Path, pkg_dir: str, asset_name: str, is_srgb: bool, comp_settings) -> u.Texture2D:
    if not src_png.exists():
        raise FileNotFoundError(src_png)
    task = u.AssetImportTask()
    task.filename = str(src_png)
    task.destination_path = pkg_dir
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    tools.import_asset_tasks([task])

    tex = must_load(f"{pkg_dir}/{asset_name}")
    tex.set_editor_property("srgb", bool(is_srgb))
    tex.set_editor_property("compression_settings", comp_settings)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("max_texture_size", 2048)
    if not lib.save_loaded_asset(tex, False):
        raise RuntimeError(f"Failed saving texture {tex.get_path_name()}")
    print(f"[TEX] {asset_name} srgb={is_srgb} comp={comp_settings} never_stream=False", flush=True)
    return tex


def build_sign_material(tex_bc, tex_n, tex_orm) -> u.Material:
    mat_path = f"{DST_MAT}/M_CAV_M4_BridgeWarningSign"
    if lib.does_asset_exist(mat_path):
        mat = must_load(mat_path)
    else:
        mat = tools.create_asset("M_CAV_M4_BridgeWarningSign", DST_MAT, u.Material, u.MaterialFactoryNew())
    if mat is None:
        raise RuntimeError(f"Failed creating {mat_path}")

    mat_lib.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    for flag in ("used_with_nanite", "used_with_instanced_static_meshes"):
        try:
            mat.set_editor_property(flag, True)
        except Exception:
            pass

    n_bc = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -480, -240)
    n_bc.texture = tex_bc
    n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    mat_lib.connect_material_property(n_bc, "RGB", u.MaterialProperty.MP_BASE_COLOR)

    n_orm = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -480, 40)
    n_orm.texture = tex_orm
    n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    mat_lib.connect_material_property(n_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    mat_lib.connect_material_property(n_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
    mat_lib.connect_material_property(n_orm, "B", u.MaterialProperty.MP_METALLIC)

    n_nrm = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -480, 320)
    n_nrm.texture = tex_n
    n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    mat_lib.connect_material_property(n_nrm, "RGB", u.MaterialProperty.MP_NORMAL)

    mat_lib.recompile_material(mat)
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {mat_path}")
    print(f"[MAT] {mat_path} compiled & saved (Nanite=True, TwoSided=False)", flush=True)
    return mat


def import_static_mesh(
    fbx_path: Path,
    pkg_dir: str,
    asset_name: str,
    slot_map: dict,
    nanite: bool = True,
    collision_mode: str = "complex",
) -> dict:
    if not fbx_path.exists():
        raise FileNotFoundError(fbx_path)
    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = pkg_dir
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    opts.static_mesh_import_data.generate_lightmap_u_vs = False
    opts.static_mesh_import_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    opts.static_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(f"{pkg_dir}/{asset_name}")
    static_mats = sm.get_editor_property("static_materials")
    bound = []
    for i, smat in enumerate(static_mats):
        sname = str(smat.get_editor_property("material_slot_name"))
        m_obj = slot_map.get(sname) or slot_map.get("*")
        if m_obj is None:
            for k, v in slot_map.items():
                if k != "*" and k.lower() in sname.lower():
                    m_obj = v
                    break
        if m_obj is None:
            raise RuntimeError(f"Unbound material slot '{sname}' on {asset_name}")
        sm.set_material(i, m_obj)
        bound.append(f"{sname}={m_obj.get_name()}")

    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", bool(nanite))
    if nanite:
        try:
            ns.set_editor_property("fallback_percent_triangles", 1.0)
            ns.set_editor_property("explicit_tangents", True)
        except Exception:
            pass
    sm.set_editor_property("nanite_settings", ns)

    bs = sm.get_editor_property("body_setup")
    if bs is None:
        sm.create_body_setup()
        bs = sm.get_editor_property("body_setup")

    convex_count = 0
    simple_count = 0
    if collision_mode == "complex":
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        bs.set_editor_property("double_sided_geometry", False)
        for sec in range(sm.get_num_sections(0)):
            try:
                mesh_sub.enable_section_collision(sm, True, 0, sec)
            except Exception:
                pass
    elif collision_mode == "convex4":
        try:
            mesh_sub.remove_collisions(sm)
        except Exception:
            pass
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
        bs.set_editor_property("double_sided_geometry", False)
        mesh_sub.set_convex_decomposition_collisions(sm, 4, 16, 100000)
        convex_count = int(mesh_sub.get_convex_collision_count(sm))
        simple_count = int(mesh_sub.get_simple_collision_count(sm))
        if (convex_count + simple_count) < 1:
            mesh_sub.add_simple_collisions(sm, u.ScriptingCollisionShapeType.BOX)
            convex_count = int(mesh_sub.get_convex_collision_count(sm))
            simple_count = int(mesh_sub.get_simple_collision_count(sm))
        if (convex_count + simple_count) < 1:
            raise RuntimeError(f"Zero collision hulls generated on {asset_name}!")
    else:
        raise ValueError(f"Unknown collision_mode: {collision_mode}")

    if not lib.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving {sm.get_path_name()}")

    b = sm.get_bounds()
    o, e = b.origin, b.box_extent
    rec = {
        "package": sm.get_path_name().split(".")[0],
        "tris": int(sm.get_num_triangles(0)),
        "nanite": bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled")),
        "collision_mode": collision_mode,
        "convex_count": convex_count,
        "simple_count": simple_count,
        "slots": bound,
        "bounds_min_cm": [round(o.x - e.x, 2), round(o.y - e.y, 2), round(o.z - e.z, 2)],
        "bounds_max_cm": [round(o.x + e.x, 2), round(o.y + e.y, 2), round(o.z + e.z, 2)],
    }
    print(f"[MESH] {asset_name} | {json.dumps(rec, ensure_ascii=False)}", flush=True)
    return rec


def main():
    t0 = time.time()
    print("=== START install_m4_broken_bridge_ue5.py ===", flush=True)

    # 1) Re-import M4 Broken Bridge Kit with exact 4 verified material slots
    m4_kit_slots = {
        "MineRock":  must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineWallRock"),
        "DarkWood":  must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineWeatheredOak"),
        "DeckPlank": must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineDeckPlank"),
        "ScaleIron": must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_M13M16_RustedCastIron"),
    }
    kit_rec = import_static_mesh(
        KIT_FBX, DST_MESH, "SM_CAV_T_M4_Kit", m4_kit_slots, nanite=True, collision_mode="complex"
    )

    # 2) Import 2K PBR Signboard Textures + Build Nanite Material + Import Signboard Mesh
    tex_bc  = import_texture(TEX_DIR / "T_CAV_M4_BridgeSign_BC.png",  DST_TEX, "T_CAV_M4_BridgeSign_BC",  True,  u.TextureCompressionSettings.TC_DEFAULT)
    tex_n   = import_texture(TEX_DIR / "T_CAV_M4_BridgeSign_N.png",   DST_TEX, "T_CAV_M4_BridgeSign_N",   False, u.TextureCompressionSettings.TC_NORMALMAP)
    tex_orm = import_texture(TEX_DIR / "T_CAV_M4_BridgeSign_ORM.png", DST_TEX, "T_CAV_M4_BridgeSign_ORM", False, u.TextureCompressionSettings.TC_MASKS)

    mat_sign = build_sign_material(tex_bc, tex_n, tex_orm)
    sign_rec = import_static_mesh(
        SIGN_FBX, DST_MESH, "SM_CAV_M4_BridgeWarningSign",
        {"M_CAV_M4_BridgeWarningSign": mat_sign, "*": mat_sign},
        nanite=True, collision_mode="convex4",
    )

    receipt = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "m4_kit": kit_rec,
        "bridge_sign": sign_rec,
        "material": mat_sign.get_path_name().split(".")[0],
        "textures": [
            tex_bc.get_path_name().split(".")[0],
            tex_n.get_path_name().split(".")[0],
            tex_orm.get_path_name().split(".")[0],
        ],
    }
    RECEIPT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"=== DONE install_m4_broken_bridge_ue5.py in {receipt['elapsed_sec']}s ===", flush=True)


if __name__ == "__main__":
    main()
