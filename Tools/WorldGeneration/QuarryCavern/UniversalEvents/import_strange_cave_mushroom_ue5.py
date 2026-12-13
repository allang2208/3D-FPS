"""UE 5.8 Headless (-NullRHI) Importer & Material Authoring for Mine-Exclusive Gold Event #15:
「奇怪的洞穴蘑菇 (strangeCaveMushroom)」 + Epic Ingredient 「洞穴荧光紫蘑菇」

Imports into permanent Always-Cook /Game/Dungeons/UniversalEvents/MineEvents/:
  - Textures/T_CAV_StrangeCaveMushroom_{BC,ORM,N,Emissive} (2048px, never_stream=False)
  - Materials/M_CAV_StrangeCaveMushroom_Body               (Nanite ON, two_sided=False, calibrated PBR + breathing violet/teal fungal bioluminescence strictly gated by VertexColor.R!)
  - Meshes/SM_DungeonEvent_StrangeCaveMushroom             (162 cm tall hero prop, Nanite ON, explicit_tangents=True, 6 convex hulls >= 1)
  - Meshes/SM_Item_CavernGlowingPurpleMushroom             (21 cm tall Epic ingredient world pickup, Nanite ON, 1 convex hull, shares exact body material = +0 MB extra VRAM)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

SRC_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/StrangeCaveMushroom")
TEX_DIR = SRC_DIR / "Textures"
FBX_HERO = SRC_DIR / "SM_DungeonEvent_StrangeCaveMushroom.fbx"
FBX_ITEM = SRC_DIR / "SM_Item_CavernGlowingPurpleMushroom.fbx"
META_PATH = SRC_DIR / "strange_cave_mushroom_metadata.json"
RECEIPT_PATH = SRC_DIR / "ue5_strange_cave_mushroom_import_receipt.json"

DST_TEX  = "/Game/Dungeons/UniversalEvents/MineEvents/Textures"
DST_MAT  = "/Game/Dungeons/UniversalEvents/MineEvents/Materials"
DST_MESH = "/Game/Dungeons/UniversalEvents/MineEvents/Meshes"

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
ed       = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)

MUSHROOM_ALBEDO_HLSL = r'''
// Physical linear-light calibration for dark wet Quarry Cavern:
// Preserves bruised violet-plum fungal pigment & sea-teal veins while grounding slate stone & wet wood cleanly.
float luma = dot(BaseCol, float3(0.2126, 0.7152, 0.0722));
float3 sat = lerp(float3(luma, luma, luma), BaseCol, 0.94);
return pow(max(sat, float3(0.0005, 0.0005, 0.0005)), 1.12) * float3(0.84, 0.82, 0.85);
'''

MUSHROOM_EMISSIVE_HLSL = r'''
// Organic breathing violet-purple & sea-teal fungal bioluminescence strictly gated by VertexColor.R
// (wet slate rock mound & rotting wood log = 0.000; caps, gills & juvenile buds = 1.0)
float pulse = 0.78 + 0.22 * sin(TimeVal * 1.45);
float mask = saturate(FungalMask);
float maxRB = max(BaseCol.r, BaseCol.b);
float violetChroma = saturate(((BaseCol.r * 0.58 + BaseCol.b * 0.92) - BaseCol.g * 1.18) * 3.2);
float violetVal = smoothstep(0.04, 0.30, maxRB);
float3 violetCapGlow = float3(0.62, 0.20, 1.00) * (violetChroma * violetVal * 0.58);
float3 tealVeinGlow = EmissiveCol * 1.25;
return (tealVeinGlow + violetCapGlow) * (mask * pulse);
'''


def import_texture(src_file: Path, asset_name: str, is_srgb: bool, compression: u.TextureCompressionSettings, is_normal: bool = False) -> u.Texture2D:
    if not src_file.exists():
        raise FileNotFoundError(src_file)
    lib.make_directory(DST_TEX)
    task = u.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = DST_TEX
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    tools.import_asset_tasks([task])

    full_path = f"{DST_TEX}/{asset_name}"
    tex = u.load_asset(full_path)
    if not tex:
        raise RuntimeError(f"Failed importing texture {full_path}")
    tex.set_editor_property("srgb", is_srgb)
    tex.set_editor_property("compression_settings", compression)
    tex.set_editor_property("max_texture_size", 2048)
    tex.set_editor_property("never_stream", False)
    if is_normal:
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    lib.save_loaded_asset(tex, False)
    print(f"[UE-TEX] {asset_name:42s} | sRGB={is_srgb} max=2048 streaming=True", flush=True)
    return tex


def build_body_material(tex_bc: u.Texture2D, tex_orm: u.Texture2D, tex_n: u.Texture2D, tex_em: u.Texture2D) -> u.Material:
    lib.make_directory(DST_MAT)
    name = "M_CAV_StrangeCaveMushroom_Body"
    full = f"{DST_MAT}/{name}"
    if lib.does_asset_exist(full):
        mat = u.load_asset(full)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating material {full}")

    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("two_sided", False)

    n_bc = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -680, -320)
    n_bc.texture = tex_bc
    n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR

    n_orm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -680, 0)
    n_orm.texture = tex_orm
    n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS

    n_nrm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -680, 280)
    n_nrm.texture = tex_n
    n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL

    n_em = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -680, 560)
    n_em.texture = tex_em
    n_em.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR

    n_vc = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -680, 820)
    n_time = ed.create_material_expression(mat, u.MaterialExpressionTime, -680, 960)

    # Calibrated BaseColor
    n_cal = ed.create_material_expression(mat, u.MaterialExpressionCustom, -280, -320)
    n_cal.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_cal.set_editor_property("description", "StrangeMushroomAlbedoCal")
    n_cal.set_editor_property("code", MUSHROOM_ALBEDO_HLSL)
    inp_bc = u.CustomInput(); inp_bc.set_editor_property("input_name", "BaseCol")
    n_cal.set_editor_property("inputs", [inp_bc])
    ed.connect_material_expressions(n_bc, "RGB", n_cal, "BaseCol")
    ed.connect_material_property(n_cal, "", u.MaterialProperty.MP_BASE_COLOR)

    # Wet fungal roughness clamp
    n_r_clamp = ed.create_material_expression(mat, u.MaterialExpressionClamp, -280, 20)
    n_r_clamp.set_editor_property("min_default", 0.30)
    n_r_clamp.set_editor_property("max_default", 0.92)
    ed.connect_material_expressions(n_orm, "G", n_r_clamp, "")

    # Subtle breathing violet/teal bioluminescence gated strictly by VertexColor.R
    n_em_cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -260, 580)
    n_em_cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_em_cust.set_editor_property("description", "StrangeMushroomBiolum")
    n_em_cust.set_editor_property("code", MUSHROOM_EMISSIVE_HLSL)
    i_ec = u.CustomInput(); i_ec.set_editor_property("input_name", "EmissiveCol")
    i_bc = u.CustomInput(); i_bc.set_editor_property("input_name", "BaseCol")
    i_fm = u.CustomInput(); i_fm.set_editor_property("input_name", "FungalMask")
    i_tm = u.CustomInput(); i_tm.set_editor_property("input_name", "TimeVal")
    n_em_cust.set_editor_property("inputs", [i_ec, i_bc, i_fm, i_tm])
    ed.connect_material_expressions(n_em, "RGB", n_em_cust, "EmissiveCol")
    ed.connect_material_expressions(n_bc, "RGB", n_em_cust, "BaseCol")
    ed.connect_material_expressions(n_vc, "R", n_em_cust, "FungalMask")
    ed.connect_material_expressions(n_time, "", n_em_cust, "TimeVal")

    ed.connect_material_property(n_orm, "B", u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(n_r_clamp, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(n_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(n_nrm, "RGB", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(n_em_cust, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[UE-MAT] Saved {full} (Nanite=True, TwoSided=False, Bioluminescent=True)", flush=True)
    return mat


def import_nanite_mesh(fbx_path: Path, asset_name: str, mat_body: u.Material, hull_count: int) -> dict:
    if not fbx_path.exists():
        raise FileNotFoundError(fbx_path)
    lib.make_directory(DST_MESH)
    full_path = f"{DST_MESH}/{asset_name}"
    if lib.does_asset_exist(full_path):
        lib.delete_asset(full_path)

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.import_animations = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

    sm = opts.static_mesh_import_data
    sm.combine_meshes = True
    sm.auto_generate_collision = False
    sm.generate_lightmap_u_vs = False
    sm.remove_degenerates = True
    sm.build_nanite = True
    sm.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sm.convert_scene = True
    sm.convert_scene_unit = False
    sm.import_uniform_scale = 100.0
    sm.force_front_x_axis = False

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = DST_MESH
    task.destination_name = asset_name
    task.replace_existing = True
    task.replace_existing_settings = True
    task.automated = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    full_path = f"{DST_MESH}/{asset_name}"
    mesh = u.load_asset(full_path)
    if not mesh:
        raise RuntimeError(f"Failed importing mesh {full_path}")

    for idx in range(len(mesh.get_editor_property("static_materials"))):
        mesh.set_material(idx, mat_body)

    ns = mesh.get_editor_property("nanite_settings").copy()
    ns.enabled = True
    ns.explicit_tangents = True
    ns.generate_fallback = u.NaniteGenerateFallback.ENABLED
    ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
    ns.fallback_percent_triangles = 1.0
    mesh.set_editor_property("nanite_settings", ns)
    if hasattr(u, "PlazaInstanceTools"):
        u.PlazaInstanceTools.build_nanite_data(mesh)

    sm_sub = mesh_sub or u.new_object(u.StaticMeshEditorSubsystem)
    sm_sub.remove_collisions(mesh)
    sm_sub.set_convex_decomposition_collisions(mesh, hull_count, 16, 60000)
    bs = mesh.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
        try:
            bs.set_editor_property("double_sided_geometry", False)
        except Exception:
            pass
    for sec in range(mesh.get_num_sections(0)):
        try:
            sm_sub.enable_section_collision(mesh, True, 0, sec)
        except Exception:
            pass
    lib.save_loaded_asset(mesh, False)

    convex_count = int(sm_sub.get_convex_collision_count(mesh))
    simple_count = int(sm_sub.get_simple_collision_count(mesh))
    if (convex_count + simple_count) < 1:
        sm_sub.add_simple_collisions(mesh, u.ScriptingCollisionShapeType.BOX)
        convex_count = int(sm_sub.get_convex_collision_count(mesh))
        simple_count = int(sm_sub.get_simple_collision_count(mesh))
        lib.save_loaded_asset(mesh, False)
    if (convex_count + simple_count) < 1:
        raise RuntimeError(f"FATAL: {asset_name} has 0 convex/simple collision hulls!")

    b = mesh.get_bounds()
    o, e = b.origin, b.box_extent
    rec = {
        "package": full_path,
        "tris": int(mesh.get_num_triangles(0)),
        "nanite": bool(mesh.get_editor_property("nanite_settings").get_editor_property("enabled")),
        "hulls": convex_count + simple_count,
        "bounds_min_cm": [round(o.x - e.x, 2), round(o.y - e.y, 2), round(o.z - e.z, 2)],
        "bounds_max_cm": [round(o.x + e.x, 2), round(o.y + e.y, 2), round(o.z + e.z, 2)],
    }
    print(f"[UE-MESH] {asset_name:42s} | {json.dumps(rec)}", flush=True)
    return rec


def main() -> None:
    t0 = time.time()
    print("=== START import_strange_cave_mushroom_ue5.py ===", flush=True)
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

    tex_bc  = import_texture(TEX_DIR / "T_CAV_StrangeCaveMushroom_BC.png",       "T_CAV_StrangeCaveMushroom_BC",       True,  u.TextureCompressionSettings.TC_DEFAULT)
    tex_orm = import_texture(TEX_DIR / "T_CAV_StrangeCaveMushroom_ORM.png",      "T_CAV_StrangeCaveMushroom_ORM",      False, u.TextureCompressionSettings.TC_MASKS)
    tex_n   = import_texture(TEX_DIR / "T_CAV_StrangeCaveMushroom_N.png",        "T_CAV_StrangeCaveMushroom_N",        False, u.TextureCompressionSettings.TC_NORMALMAP, is_normal=True)
    tex_em  = import_texture(TEX_DIR / "T_CAV_StrangeCaveMushroom_Emissive.png", "T_CAV_StrangeCaveMushroom_Emissive", True,  u.TextureCompressionSettings.TC_DEFAULT)

    mat_body = build_body_material(tex_bc, tex_orm, tex_n, tex_em)
    r_hero = import_nanite_mesh(FBX_HERO, "SM_DungeonEvent_StrangeCaveMushroom",   mat_body, hull_count=6)
    r_item = import_nanite_mesh(FBX_ITEM, "SM_Item_CavernGlowingPurpleMushroom",   mat_body, hull_count=1)

    hero_h = float(r_hero["bounds_max_cm"][2]) - float(r_hero["bounds_min_cm"][2])
    item_h = float(r_item["bounds_max_cm"][2]) - float(r_item["bounds_min_cm"][2])
    if not (165.0 <= hero_h <= 195.0):
        raise RuntimeError(f"Hero mesh scale gate failed: expected ~180 cm total height (-18..+162 cm), got {hero_h:.2f} cm ({r_hero})")
    if not (18.0 <= item_h <= 25.0):
        raise RuntimeError(f"Item mesh scale gate failed: expected ~21 cm total height, got {item_h:.2f} cm ({r_item})")

    rec = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "material": mat_body.get_path_name().split(".")[0],
        "hero_mesh": r_hero,
        "item_mesh": r_item,
    }
    RECEIPT_PATH.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"=== DONE import_strange_cave_mushroom_ue5.py in {rec['elapsed_sec']}s ===", flush=True)


if __name__ == "__main__":
    main()
