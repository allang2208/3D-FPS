"""Headless UE 5.8 Importer for Village A+B Upgrade:
1. Imports 1K AI Notice Parchment PBR + 3 1K Narrative Decal textures (~2.6 MiB total VRAM).
2. Builds 2 rain-responsive SM6 Deferred Decal masters + 3 MIs:
   - M_VDV2_GroundNarrativeDecal -> MI_VDV2_Decal_WagonRuts, MI_VDV2_Decal_HayLitter
   - M_VDV2_WallStainDecal       -> MI_VDV2_Decal_WallStain (preserves underlying v3.2 stone wall normals!)
   Plus MI_VDV2_NoticePaperAAA (parent M_VDV2_AAA_Surface).
3. Imports 9 3A Nanite StaticMeshes (5 in-place legacy upgrades + 4 new VillageDivisionV2 hero/skyline props)
   with calibrated Nanite Fallback Proxy (RELATIVE_ERROR 2.5 / 3.0) & clean simple Chaos box colliders.
4. Tunes SM_SmithWheelAndCases fallback proxy (14,092 -> RELATIVE_ERROR 2.5).

Writes receipt to F:/FPSGAMEData/ArtProduction/HillsForestPath/VillageAB_R1/ab_import_receipt.json.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import unreal as u

AB_TEX_SRC   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageAB_R1/Textures")
AB_FBX_DIR   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageAB_R1/FBX")
RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/VillageAB_R1/ab_import_receipt.json")

VDV2_TEX_DIR  = "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Textures"
VDV2_MAT_DIR  = "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Materials"
VDV2_MESH_DIR = "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes"
MPC_WEATHER   = "/Game/Weather/Materials/MPC_FPS_Weather"

LIB   = u.EditorAssetLibrary
ED    = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
ST    = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
AU    = u.GeometryScript_AssetUtils


def require(path: str):
    obj = u.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Missing UE asset: {path}")
    return obj


def save(obj):
    obj.modify()
    if not LIB.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving UE asset: {obj.get_path_name()}")


def wire(src, dst, dst_pin: str = "", src_pin: str = ""):
    ED.connect_material_expressions(src, src_pin, dst, dst_pin)


def import_tex(src_png: Path, dest_dir: str, asset_name: str, srgb: bool, comp, max_size: int):
    if not src_png.exists():
        raise RuntimeError(f"Missing texture file: {src_png}")
    pkg = f"{dest_dir}/{asset_name}"
    if LIB.does_asset_exist(pkg):
        tex = u.load_asset(pkg)
        if isinstance(tex, u.Texture2D):
            print(f"[AB-TEX-CACHED] {pkg}", flush=True)
            return tex
    task = u.AssetImportTask()
    task.filename = str(src_png)
    task.destination_path = dest_dir
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])
    tex = u.load_asset(pkg)
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Failed importing Texture2D: {pkg}")
    tex.modify()
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("compression_settings", comp)
    tex.set_editor_property("max_texture_size", max_size)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
    if comp == u.TextureCompressionSettings.TC_NORMALMAP:
        tex.set_editor_property("flip_green_channel", False)
    save(tex)
    print(f"[AB-TEX] {pkg} max={max_size} sRGB={srgb}", flush=True)
    return tex


def build_ground_decal_master(def_bc, def_n, def_msk):
    """Rain-responsive SM6 Deferred Decal (Wagon Ruts & Hay Litter). Remaps Decal UV (local Z,Y) -> (across, along)!"""
    pkg = f"{VDV2_MAT_DIR}/M_VDV2_GroundNarrativeDecal"
    if LIB.does_asset_exist(pkg):
        LIB.delete_asset(pkg)
    mat = TOOLS.create_asset("M_VDV2_GroundNarrativeDecal", VDV2_MAT_DIR, u.Material, u.MaterialFactoryNew())
    mat.modify()
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)

    uv_raw = ED.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1040, 0)
    uv = ED.create_material_expression(mat, u.MaterialExpressionCustom, -820, 0)
    uv.set_editor_property("description", "DecalUV_GroundAlign")
    uv.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT2)
    uv.set_editor_property("code", "return float2(UV.y, UV.x);")
    uv_in = u.CustomInput(); uv_in.set_editor_property("input_name", "UV")
    uv.set_editor_property("inputs", [uv_in])
    wire(uv_raw, uv, "UV")
    s_bc = ED.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -520, -280)
    s_bc.set_editor_property("parameter_name", "BaseColorTex")
    s_bc.set_editor_property("texture", def_bc)
    s_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    wire(uv, s_bc, "UVs")

    s_msk = ED.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -520, 0)
    s_msk.set_editor_property("parameter_name", "MaskTex")
    s_msk.set_editor_property("texture", def_msk)
    s_msk.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    wire(uv, s_msk, "UVs")

    s_n = ED.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -520, 280)
    s_n.set_editor_property("parameter_name", "NormalTex")
    s_n.set_editor_property("texture", def_n)
    s_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    wire(uv, s_n, "UVs")

    tint = ED.create_material_expression(mat, u.MaterialExpressionVectorParameter, -260, -340)
    tint.set_editor_property("parameter_name", "Tint")
    tint.set_editor_property("default_value", u.LinearColor(1.0, 1.0, 1.0, 1.0))

    op_sc = ED.create_material_expression(mat, u.MaterialExpressionScalarParameter, -260, -80)
    op_sc.set_editor_property("parameter_name", "OpacityScale")
    op_sc.set_editor_property("default_value", 0.85)

    wet_resp = ED.create_material_expression(mat, u.MaterialExpressionScalarParameter, -260, 20)
    wet_resp.set_editor_property("parameter_name", "RainWetResponse")
    wet_resp.set_editor_property("default_value", 0.85)

    n_str = ED.create_material_expression(mat, u.MaterialExpressionScalarParameter, -260, 220)
    n_str.set_editor_property("parameter_name", "NormalStrength")
    n_str.set_editor_property("default_value", 1.15)

    wet_n = ED.create_material_expression(mat, u.MaterialExpressionCollectionParameter, -260, 120)
    wet_n.set_editor_property("collection", require(MPC_WEATHER))
    wet_n.set_editor_property("parameter_name", "WeatherWetness")

    cust = ED.create_material_expression(mat, u.MaterialExpressionCustom, 120, -60)
    cust.set_editor_property("description", "VDV2_GroundDecalPBR")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", r'''
float w = saturate(Wet * WetResp);
float3 col = InBC * InTint * lerp(1.0, 0.56, w);
OutRough = lerp(saturate(InMask.g), 0.24, w * 0.72);
OutOpacity = saturate(InMask.r * OpScale);
return col;
''')
    ins = []
    for nm in ("InBC", "InTint", "InMask", "Wet", "WetResp", "OpScale"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        ins.append(ci)
    cust.set_editor_property("inputs", ins)
    outs = []
    for nm in ("OutRough", "OutOpacity"):
        co = u.CustomOutput()
        co.set_editor_property("output_name", nm)
        co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
        outs.append(co)
    cust.set_editor_property("additional_outputs", outs)

    wire(s_bc, cust, "InBC")
    wire(tint, cust, "InTint")
    wire(s_msk, cust, "InMask")
    wire(wet_n, cust, "Wet")
    wire(wet_resp, cust, "WetResp")
    wire(op_sc, cust, "OpScale")

    # Normal strength scaling
    n_cust = ED.create_material_expression(mat, u.MaterialExpressionCustom, 120, 260)
    n_cust.set_editor_property("description", "VDV2_DecalNormalScale")
    n_cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_cust.set_editor_property("code", "return normalize(float3(InN.xy * NStr, max(0.05, InN.z)));")
    n_ins = []
    for nm in ("InN", "NStr"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        n_ins.append(ci)
    n_cust.set_editor_property("inputs", n_ins)
    wire(s_n, n_cust, "InN")
    wire(n_str, n_cust, "NStr")

    ED.connect_material_property(cust, "", u.MaterialProperty.MP_BASE_COLOR)
    ED.connect_material_property(cust, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    ED.connect_material_property(cust, "OutOpacity", u.MaterialProperty.MP_OPACITY)
    ED.connect_material_property(n_cust, "", u.MaterialProperty.MP_NORMAL)
    ED.recompile_material(mat)
    save(mat)
    print(f"[AB-MAT] Built {pkg}", flush=True)
    return mat


def build_wall_stain_decal_master(def_bc, def_msk):
    """Rain-drip & moss wall weathering decal preserving 100% of underlying v3.2 stone masonry normals!"""
    pkg = f"{VDV2_MAT_DIR}/M_VDV2_WallStainDecal"
    if LIB.does_asset_exist(pkg):
        LIB.delete_asset(pkg)
    mat = TOOLS.create_asset("M_VDV2_WallStainDecal", VDV2_MAT_DIR, u.Material, u.MaterialFactoryNew())
    mat.modify()
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_DEFERRED_DECAL)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)

    uv_raw = ED.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1000, 0)
    uv = ED.create_material_expression(mat, u.MaterialExpressionCustom, -780, 0)
    uv.set_editor_property("description", "DecalUV_WallTopDown")
    uv.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT2)
    uv.set_editor_property("code", "return float2(UV.y, 1.0 - UV.x);")
    uv_in = u.CustomInput(); uv_in.set_editor_property("input_name", "UV")
    uv.set_editor_property("inputs", [uv_in])
    wire(uv_raw, uv, "UV")
    s_bc = ED.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -500, -180)
    s_bc.set_editor_property("parameter_name", "BaseColorTex")
    s_bc.set_editor_property("texture", def_bc)
    s_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    wire(uv, s_bc, "UVs")

    s_msk = ED.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -500, 120)
    s_msk.set_editor_property("parameter_name", "MaskTex")
    s_msk.set_editor_property("texture", def_msk)
    s_msk.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    wire(uv, s_msk, "UVs")

    tint = ED.create_material_expression(mat, u.MaterialExpressionVectorParameter, -240, -240)
    tint.set_editor_property("parameter_name", "Tint")
    tint.set_editor_property("default_value", u.LinearColor(1.0, 1.0, 1.0, 1.0))

    op_sc = ED.create_material_expression(mat, u.MaterialExpressionScalarParameter, -240, -20)
    op_sc.set_editor_property("parameter_name", "OpacityScale")
    op_sc.set_editor_property("default_value", 0.65)

    wet_n = ED.create_material_expression(mat, u.MaterialExpressionCollectionParameter, -240, 100)
    wet_n.set_editor_property("collection", require(MPC_WEATHER))
    wet_n.set_editor_property("parameter_name", "WeatherWetness")

    cust = ED.create_material_expression(mat, u.MaterialExpressionCustom, 120, -20)
    cust.set_editor_property("description", "VDV2_WallStainPBR")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", r'''
float w = saturate(Wet);
float3 col = InBC * InTint * lerp(1.0, 0.68, w);
OutRough = lerp(saturate(InMask.g), 0.28, w * 0.65);
OutOpacity = saturate(InMask.r * OpScale * lerp(1.0, 1.18, w));
return col;
''')
    ins = []
    for nm in ("InBC", "InTint", "InMask", "Wet", "OpScale"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        ins.append(ci)
    cust.set_editor_property("inputs", ins)
    outs = []
    for nm in ("OutRough", "OutOpacity"):
        co = u.CustomOutput()
        co.set_editor_property("output_name", nm)
        co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
        outs.append(co)
    cust.set_editor_property("additional_outputs", outs)

    wire(s_bc, cust, "InBC")
    wire(tint, cust, "InTint")
    wire(s_msk, cust, "InMask")
    wire(wet_n, cust, "Wet")
    wire(op_sc, cust, "OpScale")

    ED.connect_material_property(cust, "", u.MaterialProperty.MP_BASE_COLOR)
    ED.connect_material_property(cust, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    ED.connect_material_property(cust, "OutOpacity", u.MaterialProperty.MP_OPACITY)
    ED.recompile_material(mat)
    save(mat)
    print(f"[AB-MAT] Built {pkg}", flush=True)
    return mat


def make_mi(name: str, parent, tex_params: dict, scalars: dict, vectors: dict | None = None):
    pkg = f"{VDV2_MAT_DIR}/{name}"
    mi = u.load_asset(pkg) if LIB.does_asset_exist(pkg) else TOOLS.create_asset(
        name, VDV2_MAT_DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
    )
    mi.modify()
    ED.set_material_instance_parent(mi, parent)
    for k, t in tex_params.items():
        ED.set_material_instance_texture_parameter_value(mi, k, t)
    for k, v in scalars.items():
        ED.set_material_instance_scalar_parameter_value(mi, k, float(v))
    for k, rgba in (vectors or {}).items():
        ED.set_material_instance_vector_parameter_value(mi, k, u.LinearColor(*rgba))
    ED.update_material_instance(mi)
    save(mi)
    print(f"[AB-MI] {pkg}", flush=True)
    return mi


def make_kbox(cx, cy, cz, sx, sy, sz):
    box = u.KBoxElem()
    box.set_editor_property("center", u.Vector(float(cx), float(cy), float(cz)))
    box.set_editor_property("rotation", u.Rotator(0.0, 0.0, 0.0))
    box.set_editor_property("x", float(sx))
    box.set_editor_property("y", float(sy))
    box.set_editor_property("z", float(sz))
    return box


def apply_simple_boxes(mesh: u.StaticMesh, boxes: list, trace_flag):
    body = mesh.get_editor_property("body_setup")
    agg = body.get_editor_property("agg_geom")
    for k in ("convex_elems", "sphere_elems", "sphyl_elems"):
        agg.set_editor_property(k, [])
    agg.set_editor_property("box_elems", boxes)
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", trace_flag)
    if boxes:
        cooked = u.GeometryScript_Collision.get_simple_collision_from_static_mesh(mesh)
        u.GeometryScript_Collision.set_simple_collision_of_static_mesh(
            cooked, mesh, u.GeometryScriptSetSimpleCollisionOptions()
        )


def import_fresh_nanite_mesh(fbx_path: Path, dest_dir: str, asset_name: str, rel_err: float) -> u.StaticMesh:
    if not fbx_path.exists():
        raise RuntimeError(f"Missing FBX: {fbx_path}")
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.set_editor_property("reset_to_fbx_on_material_conflict", True)

    data = opts.static_mesh_import_data
    data.combine_meshes = True
    data.convert_scene = True
    data.convert_scene_unit = True
    data.force_front_x_axis = False
    data.transform_vertex_to_absolute = True
    data.bake_pivot_in_vertex = False
    data.generate_lightmap_u_vs = False
    data.auto_generate_collision = False
    data.remove_degenerates = True
    data.build_nanite = True
    data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    data.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = dest_dir
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = False
    task.save = False
    task.options = opts
    task.factory = u.FbxFactory()
    TOOLS.import_asset_tasks([task])

    imported = task.get_objects()
    mesh = imported[0] if (imported and isinstance(imported[0], u.StaticMesh)) else u.load_asset(f"{dest_dir}/{asset_name}")
    if not isinstance(mesh, u.StaticMesh):
        raise RuntimeError(f"Failed importing StaticMesh: {dest_dir}/{asset_name}")
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", True)
    ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.RELATIVE_ERROR)
    ns.set_editor_property("fallback_relative_error", float(rel_err))
    if hasattr(ST, "set_nanite_settings"):
        ST.set_nanite_settings(mesh, ns, True)
    else:
        mesh.set_editor_property("nanite_settings", ns)
        mesh.post_edit_change()
    return mesh


def bind_slots(mesh: u.StaticMesh, slot_map: dict):
    bound = {}
    for idx, slot in enumerate(mesh.static_materials):
        sn = str(slot.get_editor_property("imported_material_slot_name"))
        if sn not in slot_map:
            sn = str(slot.material_slot_name)
        if sn not in slot_map:
            raise RuntimeError(f"Unmapped slot {sn!r} on {mesh.get_name()}")
        mesh.set_material(idx, slot_map[sn])
        bound[sn] = slot_map[sn].get_path_name()
    return bound


def get_source_tris(mesh: u.StaticMesh) -> int:
    dm = u.DynamicMesh()
    AU.copy_mesh_from_static_mesh(
        mesh, dm,
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
    )
    return int(dm.get_triangle_count())


def main():
    master_aaa = require(f"{VDV2_MAT_DIR}/M_VDV2_AAA_Surface")
    mi_oak     = require(f"{VDV2_MAT_DIR}/MI_VDV2_HewnOakAAA")
    mi_sawn    = require(f"{VDV2_MAT_DIR}/MI_VDV2_SawnOakAAA")
    mi_dark    = require(f"{VDV2_MAT_DIR}/MI_VDV2_WetOakAAA")
    mi_iron    = require(f"{VDV2_MAT_DIR}/MI_VDV2_ForgedIronAAA")
    mi_lime    = require(f"{VDV2_MAT_DIR}/MI_VDV2_LimestoneAAA")
    mi_slate   = require(f"{VDV2_MAT_DIR}/MI_VDV2_RoofSlateAAA")
    mi_canvas  = require(f"{VDV2_MAT_DIR}/MI_VDV2_CanvasAAA")
    mi_banner  = require(f"{VDV2_MAT_DIR}/MI_VDV2_BannerLinenAAA")
    mi_rope    = require(f"{VDV2_MAT_DIR}/MI_VDV2_BraidedRopeAAA")
    mat_steel  = require("/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterSteel")

    # 1) Import 1K Notice Paper PBR + 3 1K Narrative Decal Texture Sets (~2.6 MiB total VRAM)
    np_bc  = import_tex(AB_TEX_SRC / "T_VDV2_NoticePaperAAA_BC.png",  VDV2_TEX_DIR, "T_VDV2_NoticePaperAAA_BC",  True,  u.TextureCompressionSettings.TC_DEFAULT,   1024)
    np_n   = import_tex(AB_TEX_SRC / "T_VDV2_NoticePaperAAA_N.png",   VDV2_TEX_DIR, "T_VDV2_NoticePaperAAA_N",   False, u.TextureCompressionSettings.TC_NORMALMAP, 1024)
    np_orm = import_tex(AB_TEX_SRC / "T_VDV2_NoticePaperAAA_ORM.png", VDV2_TEX_DIR, "T_VDV2_NoticePaperAAA_ORM", False, u.TextureCompressionSettings.TC_MASKS,     512)

    mi_notice = make_mi(
        "MI_VDV2_NoticePaperAAA", master_aaa,
        {"BaseColorTex": np_bc, "NormalTex": np_n, "ORMTex": np_orm},
        {"UVScale": 1.0, "RoughnessMin": 0.78, "RoughnessMax": 0.96, "MetallicScale": 0.0,
         "WetDarken": 0.62, "WetRoughFloor": 0.42, "MudStrength": 0.0, "EdgeWearStrength": 0.04,
         "WorldVarStrength": 0.04, "NormalStrength": 1.15},
        {"BaseColorTint": (1.0, 1.0, 1.0, 1.0)},
    )

    rut_bc  = import_tex(AB_TEX_SRC / "T_VDV2_Decal_WagonRuts_BC.png",   VDV2_TEX_DIR, "T_VDV2_Decal_WagonRuts_BC",   True,  u.TextureCompressionSettings.TC_DEFAULT,   1024)
    rut_n   = import_tex(AB_TEX_SRC / "T_VDV2_Decal_WagonRuts_N.png",    VDV2_TEX_DIR, "T_VDV2_Decal_WagonRuts_N",    False, u.TextureCompressionSettings.TC_NORMALMAP, 1024)
    rut_msk = import_tex(AB_TEX_SRC / "T_VDV2_Decal_WagonRuts_Mask.png", VDV2_TEX_DIR, "T_VDV2_Decal_WagonRuts_Mask", False, u.TextureCompressionSettings.TC_MASKS,     1024)

    hay_bc  = import_tex(AB_TEX_SRC / "T_VDV2_Decal_HayLitter_BC.png",   VDV2_TEX_DIR, "T_VDV2_Decal_HayLitter_BC",   True,  u.TextureCompressionSettings.TC_DEFAULT,   1024)
    hay_n   = import_tex(AB_TEX_SRC / "T_VDV2_Decal_HayLitter_N.png",    VDV2_TEX_DIR, "T_VDV2_Decal_HayLitter_N",    False, u.TextureCompressionSettings.TC_NORMALMAP, 1024)
    hay_msk = import_tex(AB_TEX_SRC / "T_VDV2_Decal_HayLitter_Mask.png", VDV2_TEX_DIR, "T_VDV2_Decal_HayLitter_Mask", False, u.TextureCompressionSettings.TC_MASKS,     1024)

    wst_bc  = import_tex(AB_TEX_SRC / "T_VDV2_Decal_WallStain_BC.png",   VDV2_TEX_DIR, "T_VDV2_Decal_WallStain_BC",   True,  u.TextureCompressionSettings.TC_DEFAULT,   1024)
    wst_msk = import_tex(AB_TEX_SRC / "T_VDV2_Decal_WallStain_Mask.png", VDV2_TEX_DIR, "T_VDV2_Decal_WallStain_Mask", False, u.TextureCompressionSettings.TC_MASKS,     1024)

    m_ground_decal = build_ground_decal_master(rut_bc, rut_n, rut_msk)
    m_wall_decal   = build_wall_stain_decal_master(wst_bc, wst_msk)

    make_mi(
        "MI_VDV2_Decal_WagonRuts", m_ground_decal,
        {"BaseColorTex": rut_bc, "NormalTex": rut_n, "MaskTex": rut_msk},
        {"OpacityScale": 0.78, "RainWetResponse": 1.0, "NormalStrength": 1.25},
        {"Tint": (0.95, 0.92, 0.88, 1.0)},
    )
    make_mi(
        "MI_VDV2_Decal_HayLitter", m_ground_decal,
        {"BaseColorTex": hay_bc, "NormalTex": hay_n, "MaskTex": hay_msk},
        {"OpacityScale": 0.92, "RainWetResponse": 0.40, "NormalStrength": 1.15},
        {"Tint": (0.98, 0.95, 0.86, 1.0)},
    )
    make_mi(
        "MI_VDV2_Decal_WallStain", m_wall_decal,
        {"BaseColorTex": wst_bc, "MaskTex": wst_msk},
        {"OpacityScale": 0.68},
        {"Tint": (0.94, 0.96, 0.88, 1.0)},
    )

    # 2) Import all 9 3A Nanite StaticMeshes (5 legacy in-place + 4 new VillageDivisionV2)
    specs = [
        (
            "SM_VDV2_RoadLampPost",
            VDV2_MESH_DIR,
            {"OakTimber": mi_oak, "DarkOak": mi_dark, "Limestone": mi_lime, "WroughtIron": mi_iron, "RoofSlate": mi_slate},
            [make_kbox(0.0, 0.0, 152.0, 24.0, 24.0, 316.0)],
            u.CollisionTraceFlag.CTF_USE_DEFAULT,
            2.5,
        ),
        (
            "SM_Gunshop_WaitingBench_R2",
            "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures",
            {"OakTimber": mi_oak, "SawnOak": mi_sawn, "DarkOak": mi_dark, "WroughtIron": mi_iron},
            [make_kbox(0.0, 0.0, 24.0, 160.0, 46.0, 48.0), make_kbox(0.0, 21.0, 67.0, 160.0, 14.0, 44.0)],
            u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX,
            2.5,
        ),
        (
            "SM_Gunshop_ShippingCrate_R3",
            "/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures",
            {"OakTimber": mi_oak, "SawnOak": mi_sawn, "DarkOak": mi_dark, "WroughtIron": mi_iron, "CanvasTarp": mi_canvas, "RopeHemp": mi_rope},
            [make_kbox(0.0, 0.0, 46.0, 144.0, 56.0, 94.0)],
            u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX,
            2.5,
        ),
        (
            "SM_HL_FirewoodStack",
            "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props",
            {"OakTimber": mi_oak, "SawnOak": mi_sawn, "DarkOak": mi_dark, "WroughtIron": mi_iron, "RopeHemp": mi_rope},
            [make_kbox(0.0, 0.0, 38.0, 54.0, 134.0, 86.0)],
            u.CollisionTraceFlag.CTF_USE_DEFAULT,
            3.0,
        ),
        (
            "SM_HL_ChoppingBlock",
            "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props",
            {"OakTimber": mi_oak, "SawnOak": mi_sawn, "DarkOak": mi_dark, "WroughtIron": mi_iron, "ToolSteel": mat_steel},
            [make_kbox(0.0, 0.0, 34.0, 74.0, 74.0, 76.0)],
            u.CollisionTraceFlag.CTF_USE_DEFAULT,
            3.0,
        ),
        (
            "SM_HL_LogBench",
            "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props",
            {"OakTimber": mi_oak, "SawnOak": mi_sawn, "DarkOak": mi_dark, "WroughtIron": mi_iron},
            [make_kbox(0.0, 0.0, 22.0, 42.0, 188.0, 48.0)],
            u.CollisionTraceFlag.CTF_USE_DEFAULT,
            3.0,
        ),
        (
            "SM_VDV2_OverheadPennant_5m",
            VDV2_MESH_DIR,
            {"RopeHemp": mi_rope, "BannerLinen": mi_banner, "CanvasTarp": mi_canvas, "WroughtIron": mi_iron},
            [],
            u.CollisionTraceFlag.CTF_USE_DEFAULT,
            3.0,
        ),
        (
            "SM_VDV2_OverheadPennant_8m",
            VDV2_MESH_DIR,
            {
                "RopeHemp": mi_rope, "BannerLinen": mi_banner, "CanvasTarp": mi_canvas, "WroughtIron": mi_iron,
                "OakTimber": mi_oak, "DarkOak": mi_dark, "Limestone": mi_lime, "RoofSlate": mi_slate,
            },
            [make_kbox(-380.0, 0.0, 225.0, 24.0, 24.0, 460.0), make_kbox(380.0, 0.0, 225.0, 24.0, 24.0, 460.0)],
            u.CollisionTraceFlag.CTF_USE_DEFAULT,
            3.0,
        ),
        (
            "SM_VDV2_VillageNoticeBoard",
            VDV2_MESH_DIR,
            {
                "OakTimber": mi_oak, "SawnOak": mi_sawn, "DarkOak": mi_dark, "Limestone": mi_lime,
                "RoofSlate": mi_slate, "WroughtIron": mi_iron, "RopeHemp": mi_rope, "NoticePaper": mi_notice,
            },
            [make_kbox(0.0, 0.0, 108.0, 176.0, 52.0, 220.0)],
            u.CollisionTraceFlag.CTF_USE_DEFAULT,
            2.5,
        ),
    ]

    mesh_recs = []
    for name, dest_dir, slot_map, boxes, cflag, rel_err in specs:
        fbx = AB_FBX_DIR / f"{name}.fbx"
        mesh = import_fresh_nanite_mesh(fbx, dest_dir, name, rel_err)
        bound = bind_slots(mesh, slot_map)
        apply_simple_boxes(mesh, boxes, cflag)
        LIB.set_metadata_tag(mesh, "VillageABRev", "VillageAB-R1")
        LIB.set_metadata_tag(mesh, "VillageABSha", hashlib.sha256(fbx.read_bytes()).hexdigest())
        save(mesh)

        bb = mesh.get_bounding_box()
        src_tris = get_source_tris(mesh)
        fb_tris = int(mesh.get_num_triangles(0))
        rec = {
            "name": name,
            "pkg": f"{dest_dir}/{name}",
            "src_tris": src_tris,
            "fb_tris": fb_tris,
            "rel_err": rel_err,
            "min_cm": [round(float(bb.min.x), 2), round(float(bb.min.y), 2), round(float(bb.min.z), 2)],
            "max_cm": [round(float(bb.max.x), 2), round(float(bb.max.y), 2), round(float(bb.max.z), 2)],
            "slots": len(bound),
        }
        # Strict UE-space orientation contracts!
        if name == "SM_Gunshop_WaitingBench_R2" and not (rec["max_cm"][1] > 24.0 and rec["min_cm"][1] > -24.5):
            raise RuntimeError(f"SM_Gunshop_WaitingBench_R2 Y-handedness inverted! {rec}")
        if name == "SM_VDV2_RoadLampPost" and not (rec["max_cm"][0] > 94.0):
            raise RuntimeError(f"SM_VDV2_RoadLampPost +X arm contract failed! {rec}")
        mesh_recs.append(rec)
        print(f"[AB-IMPORT] {name:30s} src={src_tris:6,d} fb={fb_tris:5,d} min={rec['min_cm']} max={rec['max_cm']}", flush=True)

    # 3) Optimize SM_SmithWheelAndCases Nanite Fallback Proxy (14,092 -> RELATIVE_ERROR 2.5!)
    smith_sm = require("/Game/WorldGeneration/TemperateHills/VillageBlacksmith/TradeSign/SM_SmithWheelAndCases")
    smith_fb0 = int(smith_sm.get_num_triangles(0))
    ns = smith_sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", True)
    ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.RELATIVE_ERROR)
    ns.set_editor_property("fallback_relative_error", 2.5)
    if hasattr(ST, "set_nanite_settings"):
        ST.set_nanite_settings(smith_sm, ns, True)
    else:
        smith_sm.set_editor_property("nanite_settings", ns)
        smith_sm.post_edit_change()
    save(smith_sm)
    smith_fb1 = int(smith_sm.get_num_triangles(0))
    print(f"[AB-OPT] SM_SmithWheelAndCases fb={smith_fb0}->{smith_fb1}", flush=True)

    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_PATH.write_text(
        json.dumps(
            {
                "revision": "VillageAB-R1",
                "meshes": mesh_recs,
                "smith_wheel_fallback": {"before": smith_fb0, "after": smith_fb1},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"VILLAGE_AB_UE5_IMPORT_OK count={len(mesh_recs)}", flush=True)


if __name__ == "__main__":
    main()
