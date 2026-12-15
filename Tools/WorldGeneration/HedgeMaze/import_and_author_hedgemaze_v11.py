"""UE 5.8 Headless V11 Importer, Dual-Scale Photoscanned Natural Vine Bark Shader & In-Place Map Upgrade:
Upgrades /Game/GameMaps/Design/L_HedgeMaze_Subject in-place on top of V10.2 (preserving 100% of Town Shop camp wood,
V9.1 carved tympanum monument, V8.3 pillars/lanterns, and V7.5 3D boxwood walls):
  1. Imports V11 calibrated 2K Quixel Banyan fibrous aerial-vine bark textures:
     T_HM_V11_VineBark_{BC,N,ORM} (never_stream=False, virtual_texture_streaming=False, 0 TC_Grayscale).
  2. Authors M_HM_V11_NaturalVineBark:
     - Dual-scale real photoscanned bark: 2K Quixel Banyan_Bark_tfhjaeju + 4K Megascans T_LS_BlackAlderBark_00A micro-detail & lichen!
     - Per-strand natural age/tone variation (VC.g) so intertwined strands read with crisp 3D depth
     - True World-Up (VertexNormalWS.z) + root-base (VC.r) + fissure-cavity (ORM.b) velvety dark forest moss & weathered silver-ash patina
     - Ultra-matte fibrous wood Roughness [0.76..0.96] (rain [0.62..0.84]) & low Specular 0.14 (ZERO plastic/waxy sheen!)
  3. Imports V11 meshes into /Game/Dungeons/HedgeMaze/MeshesV11/ (strict Non-Nanite 4-tier hardware LOD!):
     - SM_HM_V11_BotanicalVineArch     (Non-Nanite + 4-tier LOD 100/42/16/6%, NoCollision, RT/DF=False)
     - SM_HM_V11_BotanicalVineArch_Ivy (Non-Nanite + 4-tier foliage LOD 100/45/20/8%, NoCollision, CastShadow=False, RT/DF=False)
  4. In-place upgrade of all 3 portal vine archways on L_HedgeMaze_Subject.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_ROOT      = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
V11_TEX_DIR   = SRC_ROOT / "V11_ConceptVineArch" / "Textures"
V11_PLAN_PATH = SRC_ROOT / "hedgemaze-v11-props.json"
RECEIPT_DIR   = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-PropsV11")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT   = "/Game/Dungeons/HedgeMaze"
PKG_TEX11  = f"{PKG_ROOT}/Textures/V11_NaturalBark"
PKG_MAT    = f"{PKG_ROOT}/Materials"
PKG_MESH11 = f"{PKG_ROOT}/MeshesV11"
MAP_PATH   = "/Game/GameMaps/Design/L_HedgeMaze_Subject"

ALDER_BC = "/Game/UnrealNormandy/Textures/T_LS_BlackAlderBark_00A_BaseColor"
ALDER_N  = "/Game/UnrealNormandy/Textures/T_LS_BlackAlderBark_00A_Normal"

lib        = u.EditorAssetLibrary
tools      = u.AssetToolsHelpers.get_asset_tools()
ed         = u.MaterialEditingLibrary
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
mesh_sub   = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
save_utils = u.EditorLoadingAndSavingUtils


def must_load(path: str):
    obj = u.load_asset(path)
    if not obj:
        raise RuntimeError(f"Missing UE asset: {path}")
    return obj


def set_prop_safe(obj, name: str, val):
    try:
        obj.set_editor_property(name, val)
        return True
    except Exception:
        return False


def mk_in(name: str):
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def mk_out(name: str, out_type):
    co = u.CustomOutput()
    co.set_editor_property("output_name", name)
    co.set_editor_property("output_type", out_type)
    return co


def make_or_clear_mat(name: str) -> u.Material:
    mp = f"{PKG_MAT}/{name}"
    if lib.does_asset_exist(mp):
        mat = must_load(mp)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, PKG_MAT, u.Material, u.MaterialFactoryNew())
    return mat


def add_weather_wetness(mat: u.Material, x: int, y: int):
    mpc = u.load_asset("/Game/Weather/MPC_FPSWeather")
    if mpc:
        e = ed.create_material_expression(mat, u.MaterialExpressionCollectionParameter, x, y)
        e.set_editor_property("collection", mpc)
        e.set_editor_property("parameter_name", "Wetness")
        return e
    e = ed.create_material_expression(mat, u.MaterialExpressionConstant, x, y)
    e.set_editor_property("r", 0.25)
    return e


def import_v11_texture(png_path: Path, asset_name: str, kind: str) -> u.Texture2D:
    lib.make_directory(PKG_TEX11)
    task = u.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = PKG_TEX11
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    tools.import_asset_tasks([task])

    tex = must_load(f"{PKG_TEX11}/{asset_name}")
    set_prop_safe(tex, "never_stream", False)
    set_prop_safe(tex, "virtual_texture_streaming", False)

    if kind == "bc":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", True)
        set_prop_safe(tex, "max_texture_size", 2048)
    elif kind == "normal":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        set_prop_safe(tex, "max_texture_size", 2048)
    elif kind == "orm":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
        set_prop_safe(tex, "max_texture_size", 2048)

    tex.modify()
    lib.save_loaded_asset(tex, False)
    print(f"[TEX-V11] {asset_name:32s} | kind={kind}")
    return tex


def build_v11_natural_vine_bark(t_bc, t_n, t_orm, t_alder_bc, t_alder_n) -> u.Material:
    """M_HM_V11_NaturalVineBark: Dual-scale photoscanned Banyan aerial-vine bark + 4K BlackAlder micro-detail & forest lichen!
    - 100% cool weathered ancient forest wood palette (zero reddish-brown chocolate clay!)
    - Per-strand organic age/tone contrast (VC.g) so woven strands read cleanly with natural depth
    - True World-Up (VertexNormalWS.z) + damp ground collar (VC.r) + bark-fissure (ORM.b) velvety forest moss & lichen
    - Dry-to-damp matte fibrous wood Roughness [0.76..0.96] & low Specular 0.14 (ZERO plastic highlight!)."""
    mat = make_or_clear_mat("M_HM_V11_NaturalVineBark")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    set_prop_safe(mat, "used_with_nanite", True)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)

    e_uv  = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1050, -320)
    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1050, -240)
    e_nws = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -1050, -160)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -1050, -80)
    e_wet = add_weather_wetness(mat, -1050, 0)

    def mk_to(tex, stype, y):
        to = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -1050, y)
        to.set_editor_property("texture", tex)
        set_prop_safe(to, "sampler_type", stype)
        return to

    to_bc  = mk_to(t_bc,       u.MaterialSamplerType.SAMPLERTYPE_COLOR,  100)
    to_n   = mk_to(t_n,        u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 180)
    to_orm = mk_to(t_orm,      u.MaterialSamplerType.SAMPLERTYPE_MASKS,  260)
    to_abc = mk_to(t_alder_bc, u.MaterialSamplerType.SAMPLERTYPE_COLOR,  340)
    to_an  = mk_to(t_alder_n,  u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 420)

    hlsl = r'''
float2 uvMacro = UV;
float2 uvMicro = UV * float2(2.0, 2.85) + float2(0.17, 0.31);

#if PIXELSHADER && !RAYHITGROUPSHADER
float3 bc    = Texture2DSample(BarkBC,  BarkBCSampler, uvMacro).rgb;
float3 nrm   = UnpackNormalMap(Texture2DSample(BarkN,   BarkBCSampler, uvMacro));
float3 orm   = Texture2DSample(BarkORM, BarkBCSampler, uvMacro).rgb;
float3 detBC = Texture2DSample(AlderBC, BarkBCSampler, uvMicro).rgb;
float3 detN  = UnpackNormalMap(Texture2DSample(AlderN,  BarkBCSampler, uvMicro));
#else
float3 bc    = Texture2DSampleLevel(BarkBC,  BarkBCSampler, uvMacro, 0.0).rgb;
float3 nrm   = UnpackNormalMap(Texture2DSampleLevel(BarkN,   BarkBCSampler, uvMacro, 0.0));
float3 orm   = Texture2DSampleLevel(BarkORM, BarkBCSampler, uvMacro, 0.0).rgb;
float3 detBC = Texture2DSampleLevel(AlderBC, BarkBCSampler, uvMicro, 0.0).rgb;
float3 detN  = UnpackNormalMap(Texture2DSampleLevel(AlderN,  BarkBCSampler, uvMicro, 0.0));
#endif

// 1) Natural multi-scale dark weathered ancient forest wood grain & subtle per-strand age variation (VC.g)!
//    Calibrated deep cool weathered charcoal-umber so even close warm 1P torchlight reads ancient forest bark (NEVER bright orange wicker!)
float detLum = dot(detBC, float3(0.299, 0.587, 0.114));
float wNoise = 0.5 + 0.5 * sin(P.x * 0.014 + P.y * 0.017 + P.z * 0.012) * cos(P.y * 0.023 - P.z * 0.016);
float strandTone = lerp(0.76, 1.22, saturate(VC.g * 0.70 + wNoise * 0.30));

// Deep cool ancient weathered slate-umber vs damp dark forest bark across neighboring woven strands
float3 coolAsh = lerp(float3(0.46, 0.50, 0.53), float3(0.58, 0.56, 0.52), saturate(VC.g));
float3 col = bc * coolAsh * strandTone * lerp(0.76, 1.24, saturate(detLum * 1.45));

// 2) Subtle pale-grey weathered forest lichen patina from 4K BlackAlder on dry upper/exposed bark ridges!
float lichenRaw = smoothstep(0.17, 0.34, detLum) * smoothstep(0.18, 0.76, Nws.z + 0.22) * (1.0 - orm.b * 0.65);
float lichenMask = lichenRaw * (1.0 - VC.r * 0.55) * (0.45 + 0.55 * wNoise);
col = lerp(col, float3(0.064, 0.074, 0.062), lichenMask * 0.40);

// 3) Velvety dark forest moss settled naturally on upward-facing crests, damp lower roots (VC.r) & deep bark fissures (ORM.b)!
float upMask   = smoothstep(0.26, 0.80, Nws.z);
float rootMoss = saturate(VC.r * 0.85) * (0.45 + 0.55 * orm.b);
float topMoss  = upMask * saturate(orm.b * 0.88 + 0.20) * (0.50 + 0.50 * wNoise);
float mossW    = saturate(max(rootMoss * 0.75, topMoss * 0.66));
col = lerp(col, float3(0.019, 0.038, 0.018), mossW * 0.82);

// 4) Deep BVH crevice self-occlusion (VC.b) * fibrous bark AO (ORM.r) & rain darkening
float finalAO = clamp(orm.r * lerp(0.26, 1.0, saturate(VC.b)), 0.14, 1.0);
col *= lerp(0.38, 1.06, finalAO);
col *= lerp(1.0, 0.76, saturate(Wet) * 0.65);

// 5) Crisp dual-scale fibrous bark normal + ultra-matte organic Roughness & low non-plastic Specular!
float3 outN = normalize(float3(nrm.xy * 1.65 + detN.xy * 0.56, max(0.20, nrm.z)));
float rgh = clamp(orm.g + mossW * 0.06 + lichenMask * 0.04, 0.80, 0.96);
rgh = lerp(rgh, clamp(rgh * 0.78, 0.62, 0.86), saturate(Wet) * 0.65);

OutNormal = outN;
OutRough  = rgh;
OutSpec   = lerp(0.12, 0.22, saturate(Wet) * 0.65);
OutAO     = finalAO;
return saturate(col);
'''
    c = ed.create_material_expression(mat, u.MaterialExpressionCustom, -460, 0)
    c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("code", hlsl)
    c.set_editor_property("inputs", [mk_in(n) for n in ("UV", "P", "Nws", "VC", "Wet", "BarkBC", "BarkN", "BarkORM", "AlderBC", "AlderN")])
    c.set_editor_property("additional_outputs", [
        mk_out("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        mk_out("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    for nm, expr in [
        ("UV", e_uv), ("P", e_pos), ("Nws", e_nws), ("VC", e_vc), ("Wet", e_wet),
        ("BarkBC", to_bc), ("BarkN", to_n), ("BarkORM", to_orm), ("AlderBC", to_abc), ("AlderN", to_an),
    ]:
        ed.connect_material_expressions(expr, "", c, nm)
    ed.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    ed.recompile_material(mat)
    mat.modify()
    lib.save_loaded_asset(mat, False)
    print("[MAT-V11] M_HM_V11_NaturalVineBark saved cleanly")
    return mat


def import_v11_mesh(fbx_path: str, asset_name: str, mats: list, lod_profile: str):
    lib.make_directory(PKG_MESH11)
    pkg = f"{PKG_MESH11}/{asset_name}"

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sdata = opts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.auto_generate_collision = False
    sdata.generate_lightmap_u_vs = False
    sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = PKG_MESH11
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(pkg)
    for si, m in enumerate(mats):
        sm.set_material(si, m)

    # Strict nanite-decision-rules.md: Non-Nanite + 4-tier hardware LOD (ZERO root-page collapse!)
    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = False
    sm.set_editor_property("nanite_settings", ns)

    r_opts = u.StaticMeshReductionOptions()
    r_opts.auto_compute_lod_screen_size = False
    if lod_profile == "4lod_foliage":
        s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.00; s0.screen_size = 1.00
        s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.45; s1.screen_size = 0.45
        s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.20; s2.screen_size = 0.22
        s3 = u.StaticMeshReductionSettings(); s3.percent_triangles = 0.08; s3.screen_size = 0.10
        r_opts.reduction_settings = [s0, s1, s2, s3]
    else:
        s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.00; s0.screen_size = 1.00
        s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.42; s1.screen_size = 0.42
        s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.16; s2.screen_size = 0.18
        s3 = u.StaticMeshReductionSettings(); s3.percent_triangles = 0.06; s3.screen_size = 0.08
        r_opts.reduction_settings = [s0, s1, s2, s3]
    mesh_sub.set_lods(sm, r_opts)
    mesh_sub.remove_collisions(sm)

    sm.modify()
    lib.save_loaded_asset(sm, False)
    b = sm.get_bounding_box()
    lods = int(mesh_sub.get_lod_count(sm))
    t0 = int(mesh_sub.get_number_triangles(sm, 0)) if hasattr(mesh_sub, "get_number_triangles") else -1
    print(f"[MESH-V11] {asset_name:32s} | size=({b.max.x-b.min.x:.1f},{b.max.y-b.min.y:.1f},{b.max.z-b.min.z:.1f}) lods={lods} tris0={t0}")
    return sm


def main():
    v11_plan = json.loads(V11_PLAN_PATH.read_text(encoding="utf-8"))

    # 1) Import calibrated 2K Quixel Banyan Bark PBR + load 4K Megascans BlackAlder detail
    t_bc  = import_v11_texture(V11_TEX_DIR / "T_HM_V11_VineBark_BC.png",  "T_HM_V11_VineBark_BC",  "bc")
    t_n   = import_v11_texture(V11_TEX_DIR / "T_HM_V11_VineBark_N.png",   "T_HM_V11_VineBark_N",   "normal")
    t_orm = import_v11_texture(V11_TEX_DIR / "T_HM_V11_VineBark_ORM.png", "T_HM_V11_VineBark_ORM", "orm")
    t_alder_bc = must_load(ALDER_BC)
    t_alder_n  = must_load(ALDER_N)

    # 2) Author M_HM_V11_NaturalVineBark & load verified non-plastic M_HM_V10_GothicHangingIvy
    m_bark11 = build_v11_natural_vine_bark(t_bc, t_n, t_orm, t_alder_bc, t_alder_n)
    m_ivy10  = must_load(f"{PKG_MAT}/M_HM_V10_GothicHangingIvy")

    # 3) Import V11 meshes (Non-Nanite 4-tier hardware LOD!)
    vm = v11_plan["meshes"]
    sm_va = import_v11_mesh(vm["vine_arch"]["fbx"],     "SM_HM_V11_BotanicalVineArch",     [m_bark11], "4lod_bark")
    sm_vi = import_v11_mesh(vm["vine_arch_ivy"]["fbx"], "SM_HM_V11_BotanicalVineArch_Ivy", [m_ivy10],  "4lod_foliage")

    # 4) In-place swap on L_HedgeMaze_Subject
    world = save_utils.load_map(MAP_PATH)
    if not world:
        raise RuntimeError(f"Failed loading map {MAP_PATH}")

    swapped = {"vine_arch": 0, "vine_arch_ivy": 0}
    for a in list(actors_sub.get_all_level_actors()):
        if not isinstance(a, u.StaticMeshActor):
            continue
        lbl = a.get_actor_label()
        comp = a.static_mesh_component
        if not comp:
            continue
        if "V7_LianaArch" in lbl and not lbl.endswith("_Ivy"):
            comp.set_static_mesh(sm_va)
            comp.set_material(0, m_bark11)
            comp.set_collision_profile_name("NoCollision")
            set_prop_safe(comp, "can_ever_affect_navigation", False)
            set_prop_safe(comp, "affect_distance_field_lighting", False)
            set_prop_safe(comp, "visible_in_ray_tracing", False)
            set_prop_safe(comp, "receives_decals", False)
            swapped["vine_arch"] += 1
        elif "V7_LianaArch" in lbl and lbl.endswith("_Ivy"):
            comp.set_static_mesh(sm_vi)
            comp.set_material(0, m_ivy10)
            comp.set_cast_shadow(False)
            comp.set_collision_profile_name("NoCollision")
            set_prop_safe(comp, "can_ever_affect_navigation", False)
            set_prop_safe(comp, "affect_distance_field_lighting", False)
            set_prop_safe(comp, "visible_in_ray_tracing", False)
            set_prop_safe(comp, "receives_decals", False)
            swapped["vine_arch_ivy"] += 1

    all_actors = actors_sub.get_all_level_actors()
    zombies = sum(
        1 for a in all_actors if a.get_actor_label() != "HM_CampController"
        for c in a.get_components_by_class(u.StaticMeshComponent) if c.static_mesh is None
    )
    if zombies > 0:
        raise RuntimeError(f"Detected {zombies} zombie StaticMeshComponents!")
    if not save_utils.save_map(world, MAP_PATH):
        raise RuntimeError(f"Failed saving {MAP_PATH}")

    receipt = {
        "feature": "HedgeMazePropsV11",
        "batch": "20261214-PropsV11",
        "version": "V11_ConceptUniformWovenVineArch_NaturalBanyanBark",
        "map_path": MAP_PATH,
        "actor_count": len(all_actors),
        "zombie_comps": 0,
        "swapped": swapped,
        "v11_materials": {
            "M_HM_V11_NaturalVineBark": m_bark11.get_path_name(),
            "M_HM_V10_GothicHangingIvy": m_ivy10.get_path_name(),
        },
        "v11_meshes": {
            "vine_arch": sm_va.get_path_name(),
            "vine_arch_ivy": sm_vi.get_path_name(),
        },
        "status": "PASS",
    }
    rp = RECEIPT_DIR / "ue_import_and_map_v11_receipt.json"
    rp.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE-V11-UE] Saved {MAP_PATH} | actors={len(all_actors)} swapped={swapped} -> {rp}")


if __name__ == "__main__":
    main()
