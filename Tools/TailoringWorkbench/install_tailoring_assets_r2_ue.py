"""Isolated UE 5.8 asset import & photorealistic PBR shader authoring for
L-Shaped Tailoring Workbench R2 (runs fast under -NullRHI, zero shader stalls).

Imports into /Game/Building/TailoringWorkbench20261204/ preserving all existing
5 MI_TailorFabric_* material instances and M_TW_ChalkLine / M_TW_ClothSurface.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
import unreal as u

# The historical workbench installer may only build into an isolated host.
_project = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_project / "Tools" / "Build"))
from ue_python_queue import require_ue_ticket

require_ue_ticket(__file__)
_content = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve()
_package = Path("Building/TailoringWorkbench20261204")
if (_content / _package).resolve() == (_project / "Content" / _package).resolve():
    raise RuntimeError("Use an isolated workbench host. Direct production replacement is retired.")
if (_content / _package / "Materials" / "MI_TailorFabric_Wool.uasset").exists():
    raise RuntimeError("The workbench host still contains retired fabric assets. Use a clean host.")

SRC_TEX_R2 = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Building\TailoringWorkbench\R2_20261204\Textures")
SRC_TEX_V1 = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Building\TailoringWorkbench\V1_20261204\Textures")
SRC_MESH_R2 = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Building\TailoringWorkbench\R2_20261204\Meshes")
RECEIPT = _content.parent / "Saved" / ("Tailoring_" + os.environ["FPSGAME_QUEUE_BATCH"] + ".json")
if RECEIPT.exists():
    raise FileExistsError(RECEIPT)
RECEIPT.parent.mkdir(parents=True, exist_ok=True)

PKG_ROOT = "/Game/Building/TailoringWorkbench20261204"
TEX_DIR = f"{PKG_ROOT}/Textures"
MAT_DIR = f"{PKG_ROOT}/Materials"
MESH_DIR = f"{PKG_ROOT}/Meshes"

EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
u.load_module("StaticMeshEditor")
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)

report = {"batch": "TailoringWorkbench_R2_20261204", "textures": [], "materials": [], "mesh": {}}


def save_asset(obj):
    if not EAL.save_loaded_asset(obj, False):
        raise RuntimeError("Failed to save " + obj.get_path_name())


def import_tex(png_file: Path, asset_name: str, kind: str, max_size: int):
    if not png_file.exists():
        raise RuntimeError("Missing PNG: " + str(png_file))
    task = u.AssetImportTask()
    task.filename = str(png_file)
    task.destination_path = TEX_DIR
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.factory = u.TextureFactory()
    AT.import_asset_tasks([task])
    tex = u.load_asset(f"{TEX_DIR}/{asset_name}")
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Tex import failed: {asset_name}")
    if kind == "BaseColor":
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
    elif kind == "Normal":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("flip_green_channel", False)
    else:
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    tex.set_editor_property("max_texture_size", int(max_size))
    save_asset(tex)
    report["textures"].append({"name": asset_name, "size": [int(tex.blueprint_get_size_x()), int(tex.blueprint_get_size_y())], "kind": kind})
    print(f"TW_R2_TEX_OK {asset_name}", flush=True)
    return tex


def get_or_create_mat(name: str) -> u.Material:
    path = f"{MAT_DIR}/{name}"
    if EAL.does_asset_exist(path):
        mat = u.load_asset(path)
        for ex in list(MEL.get_material_expressions(mat)):
            MEL.delete_material_expression(mat, ex)
    else:
        mat = AT.create_asset(name, MAT_DIR, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    return mat


def nd(mat, cls, **props):
    n = MEL.create_material_expression(mat, cls)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def wire(src, out_name: str, dst, pin_name: str):
    if not MEL.connect_material_expressions(src, out_name, dst, pin_name):
        raise RuntimeError(f"Wire failed {src.get_name()}.{out_name} -> {dst.get_name()}.{pin_name}")


def prop(src, out_name: str, target):
    if not MEL.connect_material_property(src, out_name, target):
        raise RuntimeError(f"Prop connect failed -> {target}")


def custom_node(mat, code: str, inputs: list[tuple[str, object, str]], out_type):
    n = nd(mat, u.MaterialExpressionCustom, code=code, output_type=out_type)
    pins = []
    for pname, _, _ in inputs:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", pname)
        pins.append(ci)
    n.set_editor_property("inputs", pins)
    for pname, src, out_s in inputs:
        wire(src, out_s, n, pname)
    return n


def sample(mat, tex, stype, uv_node=None):
    n = nd(mat, u.MaterialExpressionTextureSample, texture=tex, sampler_type=stype)
    if uv_node is not None:
        wire(uv_node, "", n, "UVs")
    return n


def scalar_param(mat, name: str, default: float):
    return nd(mat, u.MaterialExpressionScalarParameter, parameter_name=name, default_value=float(default))


def vector_param(mat, name: str, rgba: tuple[float, float, float, float]):
    return nd(mat, u.MaterialExpressionVectorParameter, parameter_name=name, default_value=u.LinearColor(*rgba))


def compile_and_save_mat(mat):
    MEL.layout_material_expressions(mat)
    errs = MEL.recompile_material(mat)
    if errs:
        raise RuntimeError(f"Mat compile failed {mat.get_path_name()}: {errs}")
    save_asset(mat)
    report["materials"].append(mat.get_path_name())
    print(f"TW_R2_MAT_OK {mat.get_name()}", flush=True)
    return mat


def make_triplanar_uv_node(mat, scale_cm: float):
    wp = nd(mat, u.MaterialExpressionWorldPosition)
    wn = nd(mat, u.MaterialExpressionVertexNormalWS)
    code = f"""
    float3 an = abs(N);
    float2 uv = (an.z >= an.x && an.z >= an.y) ? P.xy : ((an.x >= an.y) ? P.yz : P.xz);
    return uv / {scale_cm:.3f};
    """
    return custom_node(mat, code, [("P", wp, ""), ("N", wn, "")], u.CustomMaterialOutputType.CMOT_FLOAT2)


def build_detail_pbr_mat(name: str, t_bc, t_orm, t_n, t_mn, t_mm,
                         cav_floor: float = 0.78, ao_floor: float = 0.56,
                         r_min: float = 0.22, r_max: float = 0.94,
                         n_str_def: float = 1.08, spec_def: float = 0.45,
                         micro_scale: float = 38.0, use_tint: bool = False):
    """Exact Potion Workbench R2 PBR shader graph:
    Albedos + World-Space Triplanar Micro-Patina + Baked Vertex-Color Contact AO + RNM Micro-Normal."""
    mat = get_or_create_mat(name)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)

    s_bc = sample(mat, t_bc, u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_orm = sample(mat, t_orm, u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    s_n = sample(mat, t_n, u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    muv = make_triplanar_uv_node(mat, micro_scale)
    s_mn = sample(mat, t_mn, u.MaterialSamplerType.SAMPLERTYPE_NORMAL, muv)
    s_mm = sample(mat, t_mm, u.MaterialSamplerType.SAMPLERTYPE_MASKS, muv)
    vc = nd(mat, u.MaterialExpressionVertexColor)

    if use_tint:
        tint = vector_param(mat, "FabricTint", (0.72, 0.66, 0.56, 1.0))
        bc_out = custom_node(
            mat,
            f"""
            float patina = lerp(0.95, 1.04, MM.r);
            float cav = lerp({cav_floor:.2f}, 1.0, VC.r);
            return BC * Tint * patina * cav;
            """,
            [("BC", s_bc, "RGB"), ("Tint", tint, "RGB"), ("MM", s_mm, "RGB"), ("VC", vc, "")],
            u.CustomMaterialOutputType.CMOT_FLOAT3,
        )
    else:
        bc_out = custom_node(
            mat,
            f"""
            float patina = lerp(0.94, 1.05, MM.r);
            float cav = lerp({cav_floor:.2f}, 1.0, VC.r);
            return BC * patina * cav;
            """,
            [("BC", s_bc, "RGB"), ("MM", s_mm, "RGB"), ("VC", vc, "")],
            u.CustomMaterialOutputType.CMOT_FLOAT3,
        )

    rp_min = scalar_param(mat, "RoughnessMin", r_min)
    rp_max = scalar_param(mat, "RoughnessMax", r_max)
    r_out = custom_node(
        mat,
        """
        float r = ORM.g + (MM.g - 0.5) * 0.08 + (1.0 - VC.r) * 0.08;
        return clamp(r, RMin, RMax);
        """,
        [("ORM", s_orm, "RGB"), ("MM", s_mm, "RGB"), ("VC", vc, ""), ("RMin", rp_min, ""), ("RMax", rp_max, "")],
        u.CustomMaterialOutputType.CMOT_FLOAT1,
    )

    m_out = custom_node(
        mat,
        "return saturate(ORM.b * lerp(0.84, 1.0, VC.r));",
        [("ORM", s_orm, "RGB"), ("VC", vc, "")],
        u.CustomMaterialOutputType.CMOT_FLOAT1,
    )

    np_str = scalar_param(mat, "NormalStrength", n_str_def)
    n_out = custom_node(
        mat,
        """
        float3 n1 = normalize(float3(N1.xy * Str, max(N1.z, 0.05)));
        float3 n2 = normalize(float3(N2.xy * 0.22, max(N2.z, 0.10)));
        return normalize(float3(n1.xy + n2.xy, n1.z * n2.z));
        """,
        [("N1", s_n, "RGB"), ("N2", s_mn, "RGB"), ("Str", np_str, "")],
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )

    ao_out = custom_node(
        mat,
        f"return lerp({ao_floor:.2f}, 1.0, saturate(ORM.r * VC.r));",
        [("ORM", s_orm, "RGB"), ("VC", vc, "")],
        u.CustomMaterialOutputType.CMOT_FLOAT1,
    )

    spec = scalar_param(mat, "Specular", spec_def)
    prop(bc_out, "", u.MaterialProperty.MP_BASE_COLOR)
    prop(r_out, "", u.MaterialProperty.MP_ROUGHNESS)
    prop(m_out, "", u.MaterialProperty.MP_METALLIC)
    prop(n_out, "", u.MaterialProperty.MP_NORMAL)
    prop(ao_out, "", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    prop(spec, "", u.MaterialProperty.MP_SPECULAR)
    return compile_and_save_mat(mat)


def build_glass_mat():
    # Authentic clear smoked antique apothecary glass (matches Potion Workbench R2 jars, zero milky-white!)
    mat = get_or_create_mat("M_TW_Glass_R2")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
    mat.set_editor_property("two_sided", True)

    bc = nd(mat, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(0.24, 0.28, 0.27, 1.0))
    rough = nd(mat, u.MaterialExpressionConstant, r=0.05)
    spec = nd(mat, u.MaterialExpressionConstant, r=0.86)
    fres = nd(mat, u.MaterialExpressionFresnel, exponent=3.8, base_reflect_fraction=0.08)
    op = custom_node(mat, "return lerp(0.10, 0.44, saturate(F));", [("F", fres, "")], u.CustomMaterialOutputType.CMOT_FLOAT1)

    prop(bc, "", u.MaterialProperty.MP_BASE_COLOR)
    prop(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    prop(spec, "", u.MaterialProperty.MP_SPECULAR)
    prop(op, "", u.MaterialProperty.MP_OPACITY)
    return compile_and_save_mat(mat)


def build_lamp_diffuser_mat():
    mat = get_or_create_mat("M_TW_LampDiffuser_R2")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    bc = nd(mat, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(0.96, 0.82, 0.56, 1.0))
    em = nd(mat, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(2.6, 1.85, 0.92, 1.0))
    rough = nd(mat, u.MaterialExpressionConstant, r=0.28)
    prop(bc, "", u.MaterialProperty.MP_BASE_COLOR)
    prop(em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    prop(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    return compile_and_save_mat(mat)


def build_chalk_mat():
    mat = get_or_create_mat("M_TW_ChalkLine")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    em = vector_param(mat, "ChalkColor", (1.65, 1.72, 1.80, 1.0))
    prop(em, "RGB", u.MaterialProperty.MP_EMISSIVE_COLOR)
    return compile_and_save_mat(mat)


def make_fabric_mi(name: str, parent_mat, rgba):
    path = f"{MAT_DIR}/{name}"
    if EAL.does_asset_exist(path):
        mi = u.load_asset(path)
    else:
        mi = AT.create_asset(name, MAT_DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent_mat)
    MEL.set_material_instance_vector_parameter_value(mi, "FabricTint", u.LinearColor(*rgba))
    save_asset(mi)
    report["materials"].append(mi.get_path_name())
    return mi


def import_workbench_mesh(mat_map: dict):
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    lod0 = SRC_MESH_R2 / "SM_TailoringWorkbench_LOD0.fbx"
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sd = opts.static_mesh_import_data
    sd.combine_meshes = True
    sd.auto_generate_collision = False
    sd.one_convex_hull_per_ucx = True
    sd.generate_lightmap_u_vs = False
    sd.convert_scene = True
    sd.convert_scene_unit = True
    sd.force_front_x_axis = False
    sd.transform_vertex_to_absolute = True
    sd.remove_degenerates = False
    sd.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    sd.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE

    task = u.AssetImportTask()
    task.filename = str(lod0)
    task.destination_path = MESH_DIR
    task.destination_name = "SM_TailoringWorkbench"
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.factory = u.FbxFactory()
    task.options = opts
    AT.import_asset_tasks([task])

    sm = u.load_asset(f"{MESH_DIR}/SM_TailoringWorkbench")
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError("Failed to import SM_TailoringWorkbench R2")

    for lod_i in (1, 2):
        res = SM_SUB.import_lod(sm, lod_i, str(SRC_MESH_R2 / f"SM_TailoringWorkbench_LOD{lod_i}.fbx"))
        if res < 0:
            raise RuntimeError(f"LOD{lod_i} import failed")

    bound = []
    for idx, slot in enumerate(sm.get_editor_property("static_materials")):
        sname = str(slot.material_slot_name)
        m = mat_map.get(sname)
        if not m:
            for k, v in mat_map.items():
                if k.lower() in sname.lower():
                    m = v
                    break
        if not m:
            raise RuntimeError(f"Unmapped slot {idx}: {sname}")
        sm.set_material(idx, m)
        bound.append({"index": idx, "slot": sname, "material": m.get_path_name()})

    lod_count = int(SM_SUB.get_lod_count(sm))
    for i in range(lod_count):
        bs = SM_SUB.get_lod_build_settings(sm, i)
        bs.use_full_precision_u_vs = True
        bs.use_high_precision_tangent_basis = True
        bs.recompute_normals = False
        bs.recompute_tangents = True
        bs.use_mikk_t_space = True
        bs.generate_lightmap_u_vs = False
        bs.remove_degenerates = False
        SM_SUB.set_lod_build_settings(sm, i, bs)
    SM_SUB.set_lod_screen_sizes(sm, [1.0, 0.36, 0.14])
    nan = sm.get_editor_property("nanite_settings")
    nan.enabled = False
    SM_SUB.set_nanite_settings(sm, nan, True)

    body = sm.get_editor_property("body_setup")
    body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AND_COMPLEX)

    # Exact TailorWorkOrigin socket at center of 122x46 cm slate-green cutting mat on L-shape Main Arm!
    # Blender (27.0, 86.0, 94.55) -> UE (27.0, -86.0, 94.55)
    sock_name = "TailorWorkOrigin"
    existing = sm.find_socket(sock_name)
    if existing is None:
        sock = u.StaticMeshSocket(outer=sm)
        sock.set_editor_property("socket_name", sock_name)
        sock.set_editor_property("relative_location", u.Vector(27.0, -86.0, 94.55))
        sock.set_editor_property("relative_rotation", u.Rotator(0.0, 0.0, 0.0))
        sm.add_socket(sock)
    else:
        existing.set_editor_property("relative_location", u.Vector(27.0, -86.0, 94.55))
        existing.set_editor_property("relative_rotation", u.Rotator(0.0, 0.0, 0.0))

    save_asset(sm)

    b = sm.get_bounds()
    bmin = b.origin - b.box_extent
    bmax = b.origin + b.box_extent
    lods_info = [{"lod": i, "triangles": int(sm.get_num_triangles(i))} for i in range(lod_count)]
    ucx_cnt = int(SM_SUB.get_convex_collision_count(sm))
    report["mesh"] = {
        "path": sm.get_path_name(),
        "bounds_min_cm": [round(float(bmin.x), 2), round(float(bmin.y), 2), round(float(bmin.z), 2)],
        "bounds_max_cm": [round(float(bmax.x), 2), round(float(bmax.y), 2), round(float(bmax.z), 2)],
        "bounds_size_cm": [round(float(b.box_extent.x * 2.0), 2), round(float(b.box_extent.y * 2.0), 2), round(float(b.box_extent.z * 2.0), 2)],
        "lods": lods_info,
        "convex_collision_hulls": ucx_cnt,
        "socket_TailorWorkOrigin": [27.0, -86.0, 94.55],
        "bound_slots": bound,
    }
    print(f"TW_R2_MESH_IMPORTED bounds_min=({bmin.x:.2f},{bmin.y:.2f},{bmin.z:.2f}) bounds_max=({bmax.x:.2f},{bmax.y:.2f},{bmax.z:.2f}) lods={lods_info} ucx={ucx_cnt}", flush=True)


def main():
    t_wood = (
        import_tex(SRC_TEX_R2 / "T_TW_WalnutPlank_R2_BaseColor.png", "T_TW_WalnutPlank_R2_BaseColor", "BaseColor", 2048),
        import_tex(SRC_TEX_R2 / "T_TW_WalnutPlank_R2_ORM.png",       "T_TW_WalnutPlank_R2_ORM",       "ORM",       2048),
        import_tex(SRC_TEX_R2 / "T_TW_WalnutPlank_R2_Normal.png",    "T_TW_WalnutPlank_R2_Normal",    "Normal",    2048),
    )
    t_end = (
        import_tex(SRC_TEX_R2 / "T_TW_WalnutEndGrain_R2_BaseColor.png", "T_TW_WalnutEndGrain_R2_BaseColor", "BaseColor", 1024),
        import_tex(SRC_TEX_R2 / "T_TW_WalnutEndGrain_R2_ORM.png",       "T_TW_WalnutEndGrain_R2_ORM",       "ORM",       1024),
        import_tex(SRC_TEX_R2 / "T_TW_WalnutEndGrain_R2_Normal.png",    "T_TW_WalnutEndGrain_R2_Normal",    "Normal",    1024),
    )
    t_surf = (
        import_tex(SRC_TEX_R2 / "T_TW_SurfaceAtlas_R2_BaseColor.png", "T_TW_SurfaceAtlas_R2_BaseColor", "BaseColor", 4096),
        import_tex(SRC_TEX_R2 / "T_TW_SurfaceAtlas_R2_ORM.png",       "T_TW_SurfaceAtlas_R2_ORM",       "ORM",       4096),
        import_tex(SRC_TEX_R2 / "T_TW_SurfaceAtlas_R2_Normal.png",    "T_TW_SurfaceAtlas_R2_Normal",    "Normal",    4096),
    )
    t_tex = (
        import_tex(SRC_TEX_R2 / "T_TW_Textiles_R2_BaseColor.png", "T_TW_Textiles_R2_BaseColor", "BaseColor", 2048),
        import_tex(SRC_TEX_R2 / "T_TW_Textiles_R2_ORM.png",       "T_TW_Textiles_R2_ORM",       "ORM",       2048),
        import_tex(SRC_TEX_R2 / "T_TW_Textiles_R2_Normal.png",    "T_TW_Textiles_R2_Normal",    "Normal",    2048),
    )
    t_mn = import_tex(SRC_TEX_R2 / "T_TW_MicroDetail_Normal.png", "T_TW_MicroDetail_Normal", "Normal", 512)
    t_mm = import_tex(SRC_TEX_R2 / "T_TW_MicroDetail_Mask.png",   "T_TW_MicroDetail_Mask",   "ORM",    512)

    # Keep V1 tileable cloth surface for the 5 MI_TailorFabric_* material instances
    t_cloth = (
        import_tex(SRC_TEX_V1 / "T_TW_ClothSurface_BaseColor.png", "T_TW_ClothSurface_BaseColor", "BaseColor", 1024),
        import_tex(SRC_TEX_V1 / "T_TW_ClothSurface_ORM.png",       "T_TW_ClothSurface_ORM",       "ORM",       1024),
        import_tex(SRC_TEX_V1 / "T_TW_ClothSurface_Normal.png",    "T_TW_ClothSurface_Normal",    "Normal",    1024),
    )

    mat_map = {
        "TW_Wood":         build_detail_pbr_mat("M_TW_Wood_R2",         *t_wood, t_mn, t_mm, cav_floor=0.76, ao_floor=0.56, r_min=0.34, r_max=0.80, n_str_def=1.15, spec_def=0.40, micro_scale=42.0),
        "TW_EndGrain":     build_detail_pbr_mat("M_TW_EndGrain_R2",     *t_end,  t_mn, t_mm, cav_floor=0.74, ao_floor=0.56, r_min=0.46, r_max=0.88, n_str_def=1.18, spec_def=0.34, micro_scale=30.0),
        "TW_SurfaceAtlas": build_detail_pbr_mat("M_TW_SurfaceAtlas_R2", *t_surf, t_mn, t_mm, cav_floor=0.80, ao_floor=0.58, r_min=0.22, r_max=0.94, n_str_def=1.08, spec_def=0.48, micro_scale=38.0),
        "TW_Textiles":     build_detail_pbr_mat("M_TW_Textiles_R2",     *t_tex,  t_mn, t_mm, cav_floor=0.78, ao_floor=0.58, r_min=0.42, r_max=0.96, n_str_def=1.05, spec_def=0.24, micro_scale=28.0),
        "TW_Glass":        build_glass_mat(),
        "TW_LampDiffuser": build_lamp_diffuser_mat(),
    }

    m_cloth = build_detail_pbr_mat("M_TW_ClothSurface", *t_cloth, t_mn, t_mm, cav_floor=0.85, ao_floor=0.72, r_min=0.55, r_max=0.94, n_str_def=1.0, spec_def=0.24, use_tint=True)
    build_chalk_mat()
    for mi_name, rgba in (
        ("MI_TailorFabric_Linen",     (0.68, 0.61, 0.49, 1.0)),
        ("MI_TailorFabric_Canvas",    (0.36, 0.42, 0.31, 1.0)),
        ("MI_TailorFabric_Leather",   (0.45, 0.24, 0.14, 1.0)),
        ("MI_TailorFabric_Runesilk",  (0.56, 0.18, 0.24, 1.0)),
        ("MI_TailorFabric_Starweave", (0.28, 0.32, 0.48, 1.0)),
    ):
        make_fabric_mi(mi_name, m_cloth, rgba)

    import_workbench_mesh(mat_map)
    RECEIPT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("TW_R2_IMPORT_ALL_OK", flush=True)


if __name__ == "__main__":
    main()
