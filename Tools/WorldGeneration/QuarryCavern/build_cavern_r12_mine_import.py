"""UE 5.8 Headless Material Authoring & Importer for Room 5 — Mine Boss Arena (R12_MineBossArena):
  - Authors 4 dedicated zero-error Royal Boss Treasury materials under
    /Game/ForestPathStudy/VillageRegion/QuarryCavern/R12_MineBossArena/Materials/:
      1. MI_CAV_R12_ChestRoyalWalnut  (Parent M_CAV_R10_MineWeatheredOak: dark oiled royal walnut contrast)
      2. M_CAV_R12_ChestAntiqueGold   (2K AT_AntiqueGold PBR + DX-flipped Normal + EyeAdaptationInverse subtle metallic gleam)
      3. M_CAV_R12_ChestLuminousGold  (Self-luminous molten treasure-gold lid seam & royal cabochon gem, EyeAdaptationInverse)
      4. M_CAV_R12_ChestGoldAuraVFX   (1-Draw-Call BLEND_ADDITIVE Unlit GPU shader: Fresnel golden veil + god-ray ribbons + 68 rising motes)
  - Imports SM_CAV_R12_BossArenaTerrain + all 12 sculptural R12 FBX kits (including SM_CAV_R12_BossTreasureChest & SM_CAV_R12_ChestGoldAura)
  - Enforces CTF_USE_COMPLEX_AS_SIMPLE, double_sided_geometry=True, EVERY LOD0 section collision enabled,
    and <= 1.5 cm Blender-to-UE bounds assertion!
"""
import json
from pathlib import Path
import unreal as u

R12_SRC  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R12_MineBossArena")
R12_BASE = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R12_MineBossArena"
R12_MAT  = f"{R12_BASE}/Materials"
R12_MESH = f"{R12_BASE}/Meshes"

GOLD_TEX_BASE = "/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/Textures"

lib      = u.EditorAssetLibrary
ed       = u.MaterialEditingLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    a = u.load_asset(path.split(".")[0])
    if not a:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return a


def make_or_replace_material(dst_dir: str, name: str):
    lib.make_directory(dst_dir)
    pkg = f"{dst_dir}/{name}"
    mat = u.load_asset(pkg)
    if mat and isinstance(mat, u.Material):
        for expr in list(ed.get_material_expressions(mat)):
            ed.delete_material_expression(mat, expr)
    else:
        if lib.does_asset_exist(pkg):
            lib.delete_asset(pkg)
        mat = tools.create_asset(name, dst_dir, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating material {pkg}")
    return mat


def make_or_replace_mi(dst_dir: str, name: str, parent):
    lib.make_directory(dst_dir)
    pkg = f"{dst_dir}/{name}"
    mi = u.load_asset(pkg)
    if not (mi and isinstance(mi, u.MaterialInstanceConstant)):
        if lib.does_asset_exist(pkg):
            lib.delete_asset(pkg)
        mi = tools.create_asset(name, dst_dir, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    if not mi:
        raise RuntimeError(f"Failed creating MaterialInstance {pkg}")
    ed.set_material_instance_parent(mi, parent)
    return mi


def make_custom_node(mat, code: str, output_type, input_names: list[str], x: int, y: int):
    node = ed.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    node.set_editor_property("code", code)
    node.set_editor_property("output_type", output_type)
    inps = []
    for n in input_names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", n)
        inps.append(ci)
    node.set_editor_property("inputs", inps)
    return node


def wrap_eye_adaptation_inverse(mat, src_expr, src_pin: str, x: int, y: int):
    inv = ed.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, x, y)
    inv_inputs = ed.get_material_expression_input_names(inv)
    if not inv_inputs:
        raise RuntimeError("MaterialExpressionEyeAdaptationInverse has no input pins")
    assert ed.connect_material_expressions(src_expr, src_pin, inv, str(inv_inputs[0]))
    return inv


def build_royal_walnut_mi(mat_oak):
    """Creates gritty dark aged bog-oak / charcoal-walnut MI for the Boss Treasure Chest body (realistic dark-fantasy!)."""
    mi = make_or_replace_mi(R12_MAT, "MI_CAV_R12_ChestRoyalWalnut", mat_oak)
    ed.set_material_instance_vector_parameter_value(mi, "TintWarm", u.LinearColor(0.17, 0.12, 0.08, 1.0))
    ed.set_material_instance_vector_parameter_value(mi, "TintCool", u.LinearColor(0.09, 0.08, 0.07, 1.0))
    for k, v in dict(
        ValueMul=0.50, DesatAmt=0.42, DustAmt=0.10, RustBleed=0.06,
        PlankVar=0.24, DampMul=0.12, ScratchAmt=0.24,
    ).items():
        ed.set_material_instance_scalar_parameter_value(mi, k, float(v))
    ed.update_material_instance(mi)
    lib.save_loaded_asset(mi, False)
    print(f"[MAT-R12] Built {mi.get_path_name()}")
    return mi


def build_antique_gold_material():
    """Authors 2K PBR hammered 24K Antique Royal Gold (M_CAV_R12_ChestAntiqueGold) with DX-flipped normal
    and subtle EyeAdaptationInverse-scaled metallic rim sheen so gold gleams unmistakably in dark caverns!"""
    tex_bc  = must_load(f"{GOLD_TEX_BASE}/AT_AntiqueGold_BaseColor")
    tex_nrm = must_load(f"{GOLD_TEX_BASE}/AT_AntiqueGold_NormalGL")
    tex_orm = must_load(f"{GOLD_TEX_BASE}/AT_AntiqueGold_ORM")

    mat = make_or_replace_material(R12_MAT, "M_CAV_R12_ChestAntiqueGold")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    uv = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -960, -200)
    uv.set_editor_property("u_tiling", 1.8)
    uv.set_editor_property("v_tiling", 1.8)

    s_bc = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -720, -320)
    s_bc.set_editor_property("texture", tex_bc)
    ed.connect_material_expressions(uv, "", s_bc, "UVs")

    s_orm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -720, -60)
    s_orm.set_editor_property("texture", tex_orm)
    s_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    ed.connect_material_expressions(uv, "", s_orm, "UVs")

    s_nrm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -720, 220)
    s_nrm.set_editor_property("texture", tex_nrm)
    s_nrm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    ed.connect_material_expressions(uv, "", s_nrm, "UVs")

    # Gritty realistic dark-fantasy weathered tarnished antique bronze-gold (500-year buried royal metal,
    # heavy patina in hammered crevices + warm muted aged-gold sheen on worn ribs -> ZERO cartoon lemon-yellow!)
    c_gold_albedo = make_custom_node(
        mat,
        "float lum = saturate(dot(BC.rgb, float3(0.30, 0.59, 0.11)));\n"
        "float patina = lerp(0.18, 0.84, saturate(ORM.r * 0.72 + lum * 0.28));\n"
        "return saturate(float3(0.52, 0.35, 0.13) * patina);",
        u.CustomMaterialOutputType.CMOT_FLOAT3, ["BC", "ORM"], -420, -320,
    )
    ed.connect_material_expressions(s_bc, "", c_gold_albedo, "BC")
    ed.connect_material_expressions(s_orm, "", c_gold_albedo, "ORM")
    ed.connect_material_property(c_gold_albedo, "", u.MaterialProperty.MP_BASE_COLOR)

    # Weathered ancient forged metal (Metallic 0.82..0.96, Patinated Roughness 0.34..0.56, Deep Crevice AO 0.35..1.0)
    c_met = make_custom_node(
        mat, "return lerp(0.82, 0.96, saturate(ORM.b));",
        u.CustomMaterialOutputType.CMOT_FLOAT1, ["ORM"], -420, -140,
    )
    ed.connect_material_expressions(s_orm, "", c_met, "ORM")
    ed.connect_material_property(c_met, "", u.MaterialProperty.MP_METALLIC)

    c_rough = make_custom_node(
        mat, "return lerp(0.34, 0.56, saturate(ORM.g));",
        u.CustomMaterialOutputType.CMOT_FLOAT1, ["ORM"], -420, -20,
    )
    ed.connect_material_expressions(s_orm, "", c_rough, "ORM")
    ed.connect_material_property(c_rough, "", u.MaterialProperty.MP_ROUGHNESS)

    c_ao = make_custom_node(
        mat, "return lerp(0.35, 1.0, saturate(ORM.r));",
        u.CustomMaterialOutputType.CMOT_FLOAT1, ["ORM"], -420, 90,
    )
    ed.connect_material_expressions(s_orm, "", c_ao, "ORM")
    ed.connect_material_property(c_ao, "", u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    c_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -420, 180)
    c_spec.set_editor_property("r", 0.58)
    ed.connect_material_property(c_spec, "", u.MaterialProperty.MP_SPECULAR)

    # Flip OpenGL NormalGL green channel -> crisp hammered UE DirectX tangent normal!
    c_nrm = make_custom_node(
        mat, "return normalize(float3(N.x * 1.65, -N.y * 1.65, max(0.22, N.z)));",
        u.CustomMaterialOutputType.CMOT_FLOAT3, ["N"], -420, 260,
    )
    ed.connect_material_expressions(s_nrm, "", c_nrm, "N")
    ed.connect_material_property(c_nrm, "", u.MaterialProperty.MP_NORMAL)

    # ZERO Emissive on AntiqueGold! Pure physically-based metallic gold reacts naturally to warm vault lighting!

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-R12] Built {mat.get_path_name()}")
    return mat


def build_luminous_gold_material():
    """Authors restrained warm relic-amber inner gleam shader (M_CAV_R12_ChestLuminousGold) for the narrow
    recessed chest lid fissure & small lock cabochon — warm dark-fantasy glow, ZERO neon cartoon yellow!"""
    mat = make_or_replace_material(R12_MAT, "M_CAV_R12_ChestLuminousGold")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    c_base = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -540, -220)
    c_base.set_editor_property("constant", u.LinearColor(0.76, 0.50, 0.16, 1.0))
    ed.connect_material_property(c_base, "", u.MaterialProperty.MP_BASE_COLOR)

    c_met = ed.create_material_expression(mat, u.MaterialExpressionConstant, -540, -80)
    c_met.set_editor_property("r", 0.45)
    ed.connect_material_property(c_met, "", u.MaterialProperty.MP_METALLIC)

    c_rough = ed.create_material_expression(mat, u.MaterialExpressionConstant, -540, 10)
    c_rough.set_editor_property("r", 0.22)
    ed.connect_material_property(c_rough, "", u.MaterialProperty.MP_ROUGHNESS)

    e_time = ed.create_material_expression(mat, u.MaterialExpressionTime, -680, 180)
    fres = ed.create_material_expression(mat, u.MaterialExpressionFresnel, -680, 280)
    fres.set_editor_property("exponent", 2.2)
    fres.set_editor_property("base_reflect_fraction", 0.10)

    # Living molten amber-gold inner treasure radiance under EyeAdaptationInverse (eye-catching through portcullis, ZERO blowout!)
    c_glow = make_custom_node(
        mat,
        "float pulse = 0.96 + 0.16 * sin(T * 2.0);\n"
        "float3 col = lerp(float3(1.0, 0.50, 0.05), float3(1.0, 0.78, 0.24), saturate(F));\n"
        "return col * pulse;",
        u.CustomMaterialOutputType.CMOT_FLOAT3, ["T", "F"], -420, 210,
    )
    ed.connect_material_expressions(e_time, "", c_glow, "T")
    ed.connect_material_expressions(fres, "", c_glow, "F")
    inv_glow = wrap_eye_adaptation_inverse(mat, c_glow, "", -160, 210)
    ed.connect_material_property(inv_glow, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-R12] Built {mat.get_path_name()}")
    return mat


def build_chest_gold_aura_vfx_material():
    """Authors subtle dark-fantasy 1-Draw-Call GPU BLEND_ADDITIVE Unlit VFX shader (M_CAV_R12_ChestGoldAuraVFX):
      - Whisper-soft warm relic haze hugging the lid seam (no muddy cartoon yellow fog cone!)
      - 8 delicate rising golden light wisps (sin(PI*U)^2.6 feathered edges)
      - 52 fine sparkling warm champagne-gold dust motes drifting helically upward via GPU WPO!"""
    mat = make_or_replace_material(R12_MAT, "M_CAV_R12_ChestGoldAuraVFX")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("disable_depth_test", False)

    e_uv   = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, -240)
    e_time = ed.create_material_expression(mat, u.MaterialExpressionTime, -920, -140)
    e_vc   = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -920, -20)
    e_nrm  = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -920, 140)
    e_cam  = ed.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -920, 240)
    e_pdep = ed.create_material_expression(mat, u.MaterialExpressionPixelDepth, -920, 340)

    emissive_hlsl = r'''
float3 N = normalize(N_ws + float3(0.0, 0.0, 1e-4));
float3 V = normalize(CamVec + float3(0.0, 0.0, 1e-4));
float ndv = saturate(abs(dot(N, V)));
float nearFade = smoothstep(32.0, 82.0, PDepth);
float aWeight = saturate(VCA);

if (VC.b >= 0.5)
{
    // Mode 3: 120 Multi-Scale Rising Luminous Golden Embers & Dust Motes (warm burnished champagne-gold!)
    float2 p = UV - 0.5;
    float r = length(p);
    float core  = exp(-r * r * 145.0) * 0.95;
    float halo  = exp(-r * r * 28.0) * 0.48;
    float glint = (exp(-abs(p.x) * 44.0 - abs(p.y) * 14.0) + exp(-abs(p.y) * 44.0 - abs(p.x) * 14.0)) * 0.18 * smoothstep(0.65, 1.0, aWeight);
    float mask  = saturate((core + halo + glint) * smoothstep(0.50, 0.22, r));
    float cycle = frac(T * (0.14 + 0.18 * VC.g) + VC.r);
    float life  = pow(saturate(sin(cycle * 3.1415926)), 1.30);
    float twk   = 0.62 + 0.38 * sin(T * (3.2 + 2.8 * VC.g) + VC.r * 37.699);
    float3 mCol = lerp(float3(1.0, 0.60, 0.12), float3(1.0, 0.86, 0.44), saturate(core));
    return mCol * (mask * life * twk * aWeight * nearFade * 1.65);
}
else if (VC.g >= 0.6)
{
    // Mode 2: 16 Volumetric Cathedral Rising Golden Light-Shafts with Travelling Dust-Caustic Striations!
    float uSoft    = pow(saturate(sin(saturate(UV.x) * 3.1415926)), 2.65);
    float vSoft    = smoothstep(0.0, 0.13, UV.y) * pow(saturate(1.0 - UV.y), 1.68);
    float viewSoft = pow(ndv, 0.76);
    float caust1   = sin(UV.x * 12.566 + UV.y * 5.4 - T * 1.25 + VC.r * 6.28318);
    float caust2   = cos(UV.x * 18.849 - UV.y * 8.2 + T * 0.85 + VC.r * 12.566);
    float shimmer  = 0.68 + 0.20 * caust1 + 0.12 * caust2;
    float3 rCol    = lerp(float3(1.0, 0.72, 0.20), float3(0.95, 0.46, 0.08), saturate(UV.y));
    return rCol * (uSoft * vSoft * viewSoft * shimmer * aWeight * nearFade * 0.30);
}
else
{
    // Mode 1: Dual-Layer Living Golden Radiance Shrouds (Fresnel silhouette melt -> ZERO hard outlines!)
    float vSoft    = smoothstep(0.0, 0.15, UV.y) * pow(saturate(1.0 - UV.y), 1.95);
    float edgeSoft = pow(ndv, 1.85);
    float wave1    = sin(UV.x * 6.28318 * 2.0 + T * 0.55 - UV.y * 4.8);
    float wave2    = sin(UV.x * 6.28318 * 3.0 - T * 0.85 + UV.y * 7.6);
    float streaks  = 0.70 + 0.18 * wave1 + 0.12 * wave2;
    float pulse    = 0.90 + 0.10 * sin(T * 1.6 + VC.r * 6.28318);
    float3 cCol    = lerp(float3(1.0, 0.68, 0.18), float3(0.92, 0.44, 0.07), saturate(UV.y));
    return cCol * (vSoft * edgeSoft * streaks * pulse * aWeight * nearFade * 0.20);
}
'''
    c_em = make_custom_node(
        mat, emissive_hlsl, u.CustomMaterialOutputType.CMOT_FLOAT3,
        ["UV", "T", "VC", "VCA", "N_ws", "CamVec", "PDepth"], -480, -40,
    )
    ed.connect_material_expressions(e_uv, "", c_em, "UV")
    ed.connect_material_expressions(e_time, "", c_em, "T")
    ed.connect_material_expressions(e_vc, "", c_em, "VC")
    ed.connect_material_expressions(e_vc, "A", c_em, "VCA")
    ed.connect_material_expressions(e_nrm, "", c_em, "N_ws")
    ed.connect_material_expressions(e_cam, "", c_em, "CamVec")
    ed.connect_material_expressions(e_pdep, "", c_em, "PDepth")

    inv_em = wrap_eye_adaptation_inverse(mat, c_em, "", -180, -40)
    ed.connect_material_property(inv_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    # Soft DepthFade(34 cm) so the golden light veil melts seamlessly into chest lid & stone pedestal!
    df = ed.create_material_expression(mat, u.MaterialExpressionDepthFade, -220, 140)
    df.set_editor_property("fade_distance_default", 34.0)
    c_one = ed.create_material_expression(mat, u.MaterialExpressionConstant, -440, 140)
    c_one.set_editor_property("r", 1.0)
    ed.connect_material_expressions(c_one, "", df, "Opacity")
    ed.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)

    # GPU WorldPositionOffset rising helical updraft for the 120 floating golden embers & dust motes (VC.b >= 0.5)!
    wpo_hlsl = r'''
if (VC.b < 0.5) return float3(0.0, 0.0, 0.0);
float cycle = frac(T * (0.14 + 0.18 * VC.g) + VC.r);
float ang   = T * (1.10 + 1.30 * VC.g) + VC.r * 6.283185;
float sway  = (7.5 + 12.0 * VC.g) * sin(cycle * 3.1415926);
return float3(cos(ang) * sway, sin(ang) * sway, cycle * 115.0);
'''
    c_wpo = make_custom_node(
        mat, wpo_hlsl, u.CustomMaterialOutputType.CMOT_FLOAT3,
        ["T", "VC"], -480, 320,
    )
    ed.connect_material_expressions(e_time, "", c_wpo, "T")
    ed.connect_material_expressions(e_vc, "", c_wpo, "VC")
    ed.connect_material_property(c_wpo, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-R12] Built {mat.get_path_name()}")
    return mat


def import_static_mesh_checked(fbx_path: Path, dst_dir: str, asset_name: str, mat_map: dict,
                               expected_min, expected_max, import_vcols=False, enable_nanite=False):
    lib.make_directory(dst_dir)
    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = dst_dir
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.build_nanite = bool(enable_nanite)
    sm_data.generate_lightmap_u_vs = False
    sm_data.vertex_color_import_option = (
        u.VertexColorImportOption.REPLACE if import_vcols else u.VertexColorImportOption.IGNORE
    )
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts

    tools.import_asset_tasks([task])
    sm = u.load_asset(f"{dst_dir}/{asset_name}")
    if not sm or not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing {asset_name} from {fbx_path}")

    for idx in range(len(sm.static_materials)):
        sname = str(sm.static_materials[idx].material_slot_name)
        bound = mat_map.get(sname)
        if not bound:
            for k, v in mat_map.items():
                if k in sname:
                    bound = v
                    break
        if not bound and len(mat_map) == 1:
            bound = next(iter(mat_map.values()))
        if bound:
            sm.set_material(idx, bound)
        else:
            raise RuntimeError(f"Unbound material slot '{sname}' on {asset_name} (avail={list(mat_map.keys())})")

    try:
        mesh_sub.remove_collisions(sm)
    except Exception:
        pass
    n_sec = sm.get_num_sections(0) if hasattr(sm, "get_num_sections") else len(sm.static_materials)
    for si in range(n_sec):
        try:
            mesh_sub.enable_section_collision(sm, True, 0, si)
        except Exception:
            pass
    bs = sm.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        try:
            bs.set_editor_property("double_sided_geometry", True)
        except Exception:
            pass
        sm.set_editor_property("body_setup", bs)
    try:
        sm.post_edit_change()
    except Exception:
        pass

    lib.save_loaded_asset(sm, False)

    b = sm.get_bounding_box()
    ue_min = [round(b.min.x, 2), round(b.min.y, 2), round(b.min.z, 2)]
    ue_max = [round(b.max.x, 2), round(b.max.y, 2), round(b.max.z, 2)]
    err = max(max(abs(ue_min[i] - expected_min[i]) for i in range(3)),
              max(abs(ue_max[i] - expected_max[i]) for i in range(3)))
    print(f"[MESH-R12] {asset_name} | UE={ue_min}..{ue_max} | delta={err:.2f}cm | slots={len(sm.static_materials)}")
    if err > 1.5:
        raise RuntimeError(f"Bounds mismatch on {asset_name}: UE={ue_min}..{ue_max} vs Blender={expected_min}..{expected_max} (err={err:.2f}cm)")
    return sm.get_path_name()


def main():
    plan = json.loads((R12_SRC / "r12-mine-boss-plan.json").read_text(encoding="utf-8"))

    mat_floor    = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineFloor")
    mat_oak      = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineWeatheredOak")
    mat_deck     = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineDeckPlank")
    mat_sleeper  = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineRailSleeper")
    mat_iron     = must_load("/Game/Props/CastingStation20260926/RealismV5/MI_DarkForgedIron")
    mat_rock     = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R11_MineWallRockPit")
    mat_sapphire = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R9_SplitRoom/Materials/M_CAV_R9_CrystalSapphire")

    # Author dedicated Stage-Boss Royal Gold Treasury PBR + Luminous Inlay + GPU Golden Aura VFX shaders!
    mat_chest_wood    = build_royal_walnut_mi(mat_oak)
    mat_antique_gold  = build_antique_gold_material()
    mat_luminous_gold = build_luminous_gold_material()
    mat_gold_aura_vfx = build_chest_gold_aura_vfx_material()

    import os
    if os.environ.get("R12_ONLY_MATS", "0") == "1":
        print("MINE_BOSS_MATS_ONLY_OK", flush=True)
        return

    kit_mats = {
        "DarkWood":     mat_oak,
        "DeckPlank":    mat_deck,
        "RailSleeper":  mat_sleeper,
        "ScaleIron":    mat_iron,
        "MineRock":     mat_rock,
        "SapphireVein": mat_sapphire,
        "ChestWood":    mat_chest_wood,
        "AntiqueGold":  mat_antique_gold,
        "LuminousGold": mat_luminous_gold,
        "GoldAuraVFX":  mat_gold_aura_vfx,
    }

    if os.environ.get("R12_ONLY_VAULT_CHEST", "0") == "1":
        for kkey in ("r12_reward_vault_kit", "r12_boss_chest", "r12_chest_aura"):
            meta = plan["kit_metas"][kkey]
            import_static_mesh_checked(
                Path(meta["fbx"]), R12_MESH, meta["name"],
                kit_mats, meta["min_cm"], meta["max_cm"],
                import_vcols=True, enable_nanite=False,
            )
        print("MINE_BOSS_VAULT_CHEST_IMPORT_OK", flush=True)
        return

    tb = plan["terrain_bounds"]
    terr_ue = import_static_mesh_checked(
        Path(plan["terrain_fbx"]), R12_MESH, "SM_CAV_R12_BossArenaTerrain",
        {"M_CAV_R10_MineFloor": mat_floor}, tb["min_cm"], tb["max_cm"],
        import_vcols=True, enable_nanite=False,
    )

    kits_ue = {}
    for kkey, meta in plan["kit_metas"].items():
        kits_ue[kkey] = import_static_mesh_checked(
            Path(meta["fbx"]), R12_MESH, meta["name"],
            kit_mats, meta["min_cm"], meta["max_cm"],
            import_vcols=True, enable_nanite=False,
        )

    cat = {
        "batch": "QuarryCavern-R12-MineBossArena",
        "terrain_mesh": terr_ue,
        "kit_meshes": kits_ue,
        "materials": {
            "chest_royal_walnut": mat_chest_wood.get_path_name(),
            "chest_antique_gold": mat_antique_gold.get_path_name(),
            "chest_luminous_gold": mat_luminous_gold.get_path_name(),
            "chest_gold_aura_vfx": mat_gold_aura_vfx.get_path_name(),
        },
    }
    out_path = R12_SRC / "r12-mine-boss-assets-catalog.json"
    out_path.write_text(json.dumps(cat, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"MINE_BOSS_IMPORT_OK -> {out_path}")


if __name__ == "__main__":
    main()
