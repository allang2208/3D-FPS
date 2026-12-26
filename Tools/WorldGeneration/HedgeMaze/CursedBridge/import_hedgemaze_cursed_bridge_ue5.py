"""UE 5.8 Headless (-NullRHI) Importer for HedgeMaze Exclusive Crimson Event #18
「诡异的深渊断桥 (hedgeCursedBridge)」.

Creates 2 ultra-lightweight 0-texture SM6 materials (+0 MB texture VRAM):
  - /Game/Dungeons/HedgeMaze/CursedBridge/Materials/M_HM_CB_AbyssVoid
      (Opaque Unlit, used_with_nanite=True -> swallows outdoor sky/Lumen light into pure pitch-black void!)
  - /Game/Dungeons/HedgeMaze/CursedBridge/Materials/M_HM_CB_AbyssDarkMist
      (Translucent Unlit DepthFade, used_with_nanite=False -> 6-layer swirling dark-charcoal/black abyssal fog!)

Imports all 6 FBXs into /Game/Dungeons/HedgeMaze/CursedBridge/Meshes/ (already inside AlwaysCook /Game/Dungeons/HedgeMaze!):
  - SM_HM_CB_AbyssShaft_5x4    (Nanite=True, fallback=1.0, ComplexCol)
  - SM_HM_CB_AbyssShaft_6x4    (Nanite=True, fallback=1.0, ComplexCol)
  - SM_HM_CB_BrokenBridge      (Nanite=True, fallback=1.0, ComplexCol)
  - SM_HM_CB_BridgeRepairSpan  (Non-Nanite, 3 LODs [1.0, 0.35, 0.14], ComplexCol)
  - SM_HM_CB_AbyssMist_5x4     (Non-Nanite, NoCollision)
  - SM_HM_CB_AbyssMist_6x4     (Non-Nanite, NoCollision)
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/CursedBridge/V2")
PROD_DIR = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261225-CursedBridge")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT = PROD_DIR / "hedgemaze_cursed_bridge_ue5_receipt.json"

DST_MESH = "/Game/Dungeons/HedgeMaze/CursedBridge/Meshes"
DST_MAT  = "/Game/Dungeons/HedgeMaze/CursedBridge/Materials"

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
mat_lib  = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    obj = lib.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Failed to load UE asset: {path}")
    return obj


def build_abyss_void_material() -> u.Material:
    """0-texture Opaque Unlit pitch-black abyss void shader (Nanite-compatible, immune to skylight bounce!)."""
    mat_path = f"{DST_MAT}/M_HM_CB_AbyssVoid"
    if lib.does_asset_exist(mat_path):
        mat = must_load(mat_path)
    else:
        mat = tools.create_asset("M_HM_CB_AbyssVoid", DST_MAT, u.Material, u.MaterialFactoryNew())
    if mat is None:
        raise RuntimeError(f"Failed creating {mat_path}")

    mat_lib.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_static_lighting", True)
    for fog_prop in ("apply_cloud_fogging", "compute_fog_per_pixel"):
        try:
            mat.set_editor_property(fog_prop, False)
        except Exception:
            pass

    n_wp = mat_lib.create_material_expression(mat, u.MaterialExpressionWorldPosition, -560, -80)
    n_cust = mat_lib.create_material_expression(mat, u.MaterialExpressionCustom, -260, -80)
    n_cust.set_editor_property("description", "HM_CB_AbyssVoid_SM6")
    n_cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_cust.set_editor_property("code", r'''
// Pure absolute-zero pitch-black abyss void (0.0 * exposure == 0.0 even under dark nocturnal auto-exposure!)
return float3(0.0, 0.0, 0.0);
''')
    in_p = u.CustomInput()
    in_p.set_editor_property("input_name", "P")
    n_cust.set_editor_property("inputs", [in_p])

    assert mat_lib.connect_material_expressions(n_wp, "", n_cust, "P")
    assert mat_lib.connect_material_property(n_cust, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    mat_lib.recompile_material(mat)
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {mat_path}")
    print(f"[MAT] {mat_path} compiled & saved (Opaque Unlit Nanite-ready pitch-black abyss void)", flush=True)
    return mat


def build_abyss_dark_mist_material() -> u.Material:
    """0-texture Translucent Unlit DepthFade pitch-black swirling abyss mist (blocks outdoor moonlight bounce!)."""
    mat_path = f"{DST_MAT}/M_HM_CB_AbyssDarkMist"
    if lib.does_asset_exist(mat_path):
        mat = must_load(mat_path)
    else:
        mat = tools.create_asset("M_HM_CB_AbyssDarkMist", DST_MAT, u.Material, u.MaterialFactoryNew())
    if mat is None:
        raise RuntimeError(f"Failed creating {mat_path}")

    mat_lib.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_nanite", False)
    # CRITICAL: Opt out of ExponentialHeightFog so deep negative-Z abyss mist NEVER turns blue-grey!
    for fog_prop in ("use_translucency_vertex_fog", "compute_fog_per_pixel", "apply_cloud_fogging"):
        try:
            mat.set_editor_property(fog_prop, False)
        except Exception:
            pass
    try:
        mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    except Exception:
        pass

    n_wp = mat_lib.create_material_expression(mat, u.MaterialExpressionWorldPosition, -860, -180)
    n_t  = mat_lib.create_material_expression(mat, u.MaterialExpressionTime, -860, -20)
    n_vc = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexColor, -860, 140)

    n_cust = mat_lib.create_material_expression(mat, u.MaterialExpressionCustom, -520, -60)
    n_cust.set_editor_property("description", "HM_CB_AbyssDarkMist_SM6")
    n_cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    n_cust.set_editor_property("code", r'''
float ph = VC.b * 17.43;
float2 uv1 = P.xy * 0.0024 + float2(T * 0.026 + ph, -T * 0.018 + ph * 0.7);
float2 uv2 = P.xy * 0.0052 + float2(-T * 0.020 - ph * 0.5, T * 0.024 + ph * 1.2);
float w1 = 0.5 + 0.25 * sin(uv1.x * 3.1 + sin(uv1.y * 2.4)) + 0.25 * cos(uv1.y * 2.9 - cos(uv1.x * 2.2));
float w2 = 0.5 + 0.25 * sin(uv2.x * 4.3 - uv2.y * 2.7) + 0.25 * cos(uv2.y * 3.8 + uv2.x * 3.1);
float mistNoise = saturate(w1 * 0.62 + w2 * 0.38);

// Pure pitch-black ink abyssal veil (zero blue tint, zero ExponentialHeightFog, smooth 8-layer feathering -> NO hard waterline!)
float3 col = float3(0.0, 0.0, 0.0);
float waveMod = saturate(0.70 + 0.30 * mistNoise);
// Upper graduated layers use VC.r (0.22 -> 0.93) modulated by swirling noise; deep bottom seals (VC.r >= 0.97) lock to 100% pure black!
float op = (VC.r >= 0.97) ? 1.0 : saturate(VC.r * waveMod);
return float4(col, op);
''')

    in_p = u.CustomInput(); in_p.set_editor_property("input_name", "P")
    in_t = u.CustomInput(); in_t.set_editor_property("input_name", "T")
    in_vc = u.CustomInput(); in_vc.set_editor_property("input_name", "VC")
    n_cust.set_editor_property("inputs", [in_p, in_t, in_vc])

    assert mat_lib.connect_material_expressions(n_wp, "", n_cust, "P")
    assert mat_lib.connect_material_expressions(n_t,  "", n_cust, "T")
    assert mat_lib.connect_material_expressions(n_vc, "", n_cust, "VC")

    n_rgb = mat_lib.create_material_expression(mat, u.MaterialExpressionComponentMask, -260, -140)
    n_rgb.set_editor_property("r", True); n_rgb.set_editor_property("g", True)
    n_rgb.set_editor_property("b", True); n_rgb.set_editor_property("a", False)
    assert mat_lib.connect_material_expressions(n_cust, "", n_rgb, "")
    assert mat_lib.connect_material_property(n_rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    n_a = mat_lib.create_material_expression(mat, u.MaterialExpressionComponentMask, -260, 40)
    n_a.set_editor_property("r", False); n_a.set_editor_property("g", False)
    n_a.set_editor_property("b", False); n_a.set_editor_property("a", True)
    assert mat_lib.connect_material_expressions(n_cust, "", n_a, "")

    n_f_lo = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -520, 220)
    n_f_lo.set_editor_property("r", 42.0)
    n_f_hi = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -520, 300)
    n_f_hi.set_editor_property("r", 168.0)
    n_lerp = mat_lib.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -280, 220)
    assert mat_lib.connect_material_expressions(n_f_lo, "", n_lerp, "A")
    assert mat_lib.connect_material_expressions(n_f_hi, "", n_lerp, "B")
    assert mat_lib.connect_material_expressions(n_vc,   "G", n_lerp, "Alpha")

    n_df = mat_lib.create_material_expression(mat, u.MaterialExpressionDepthFade, -40, 80)
    assert mat_lib.connect_material_expressions(n_a,    "", n_df, "Opacity")
    assert mat_lib.connect_material_expressions(n_lerp, "", n_df, "FadeDistance")
    assert mat_lib.connect_material_property(n_df, "", u.MaterialProperty.MP_OPACITY)

    mat_lib.recompile_material(mat)
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {mat_path}")
    print(f"[MAT] {mat_path} compiled & saved (Translucent Unlit DepthFade pitch-black mist)", flush=True)
    return mat


def build_abyss_wall_fade_material() -> u.Material:
    """+0 MB VRAM Nanite-ready Opaque ashlar retaining wall shader fading seamlessly via VC.r into pure 0.0 pitch-black abyss!"""
    mat_path = f"{DST_MAT}/M_HM_CB_AbyssWallFade"
    if lib.does_asset_exist(mat_path):
        mat = must_load(mat_path)
    else:
        mat = tools.create_asset("M_HM_CB_AbyssWallFade", DST_MAT, u.Material, u.MaterialFactoryNew())
    if mat is None:
        raise RuntimeError(f"Failed creating {mat_path}")

    mat_lib.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_static_lighting", True)
    for fog_prop in ("apply_cloud_fogging", "compute_fog_per_pixel"):
        try:
            mat.set_editor_property(fog_prop, False)
        except Exception:
            pass

    t_bc  = must_load("/Game/Dungeons/HedgeMaze/HiddenPassage/Textures/T_HM_HP_WallAshlar_BC")
    t_n   = must_load("/Game/Dungeons/HedgeMaze/HiddenPassage/Textures/T_HM_HP_WallAshlar_N")
    t_orm = must_load("/Game/Dungeons/HedgeMaze/HiddenPassage/Textures/T_HM_HP_WallAshlar_ORM")

    n_uv  = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, -220)
    n_wp  = mat_lib.create_material_expression(mat, u.MaterialExpressionWorldPosition,     -920, -130)
    n_vc  = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexColor,       -920,  -40)

    n_bc  = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -660, -240)
    n_bc.set_editor_property("texture", t_bc)
    n_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    n_nrm = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -660, 0)
    n_nrm.set_editor_property("texture", t_n)
    n_nrm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    n_orm = mat_lib.create_material_expression(mat, u.MaterialExpressionTextureSample, -660, 240)
    n_orm.set_editor_property("texture", t_orm)
    n_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    assert mat_lib.connect_material_expressions(n_uv, "", n_bc,  "UVs")
    assert mat_lib.connect_material_expressions(n_uv, "", n_nrm, "UVs")
    assert mat_lib.connect_material_expressions(n_uv, "", n_orm, "UVs")

    n_cust = mat_lib.create_material_expression(mat, u.MaterialExpressionCustom, -320, -60)
    n_cust.set_editor_property("description", "HM_CB_AbyssWallFade_SM6")
    n_cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_cust.set_editor_property("code", r'''
// VC.r = elevation-independent depth fade (1.0 at chasm lip Z>=-14cm -> 0.0 absolute pitch-black by Z=-215cm!)
// VC.b = 24-ray BVH cavity AO
float rawFade = saturate(VC.r);
float swirl = sin(P.x * 0.015 + P.y * 0.012) * cos(P.y * 0.019 - P.x * 0.010) * 0.12;
float fade = saturate(rawFade + swirl * smoothstep(0.04, 0.38, rawFade) * (1.0 - smoothstep(0.72, 0.99, rawFade)));
float ao   = clamp(ORM.r * lerp(0.42, 1.0, saturate(VC.b)), 0.15, 1.0);
// Damp cool dark-slate chasm masonry that dissolves cleanly into 0.0 black (zero specular sheen deep in abyss!)
float3 col = BC.rgb * float3(0.55, 0.59, 0.65) * lerp(0.48, 1.0, ao) * fade;
OutRough = lerp(1.0, clamp(ORM.g, 0.48, 0.94), fade);
OutSpec  = 0.24 * fade * fade;
OutAO    = ao * fade;
return col;
''')
    ins = []
    for nm in ("BC", "ORM", "VC", "P"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); ins.append(ci)
    n_cust.set_editor_property("inputs", ins)
    outs = []
    for nm in ("OutRough", "OutSpec", "OutAO"):
        co = u.CustomOutput(); co.set_editor_property("output_name", nm); co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1); outs.append(co)
    n_cust.set_editor_property("additional_outputs", outs)

    assert mat_lib.connect_material_expressions(n_bc,  "", n_cust, "BC")
    assert mat_lib.connect_material_expressions(n_orm, "", n_cust, "ORM")
    assert mat_lib.connect_material_expressions(n_vc,  "", n_cust, "VC")
    assert mat_lib.connect_material_expressions(n_wp,  "", n_cust, "P")

    assert mat_lib.connect_material_property(n_cust, "return",   u.MaterialProperty.MP_BASE_COLOR)
    assert mat_lib.connect_material_property(n_nrm,  "",         u.MaterialProperty.MP_NORMAL)
    assert mat_lib.connect_material_property(n_cust, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    assert mat_lib.connect_material_property(n_cust, "OutSpec",  u.MaterialProperty.MP_SPECULAR)
    assert mat_lib.connect_material_property(n_cust, "OutAO",    u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    mat_lib.recompile_material(mat)
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {mat_path}")
    print(f"[MAT] {mat_path} compiled & saved (+0 MB VRAM Nanite abyss depth-fade ashlar)", flush=True)
    return mat


def import_mesh(
    fbx_path: Path,
    asset_name: str,
    slot_map: dict,
    nanite: bool,
    solid: bool,
    num_lods: int = 1,
    lod_screen_sizes: list[float] | None = None,
) -> dict:
    if not fbx_path.exists():
        raise FileNotFoundError(fbx_path)
    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = DST_MESH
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
    opts.static_mesh_import_data.import_uniform_scale = 1.0
    task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(f"{DST_MESH}/{asset_name}")
    bound = []
    for i, smat in enumerate(sm.get_editor_property("static_materials")):
        sname = str(smat.get_editor_property("material_slot_name"))
        m_obj = slot_map.get(sname) or slot_map.get("*")
        if m_obj is None:
            for k, v in slot_map.items():
                if k != "*" and k.lower() in sname.lower():
                    m_obj = v
                    break
        if m_obj is None:
            raise RuntimeError(f"Unbound slot '{sname}' on {asset_name}")
        sm.set_material(i, m_obj)
        bound.append(f"{sname}={m_obj.get_name()}")

    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", bool(nanite))
    if nanite:
        try:
            ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
        except Exception:
            pass
        ns.set_editor_property("fallback_percent_triangles", 1.0)
        ns.set_editor_property("explicit_tangents", True)
    sm.set_editor_property("nanite_settings", ns)

    if not nanite and num_lods > 1:
        red_opts = u.StaticMeshReductionOptions()
        red_opts.auto_compute_lod_screen_size = False
        pcts = [1.0, 0.50, 0.22][:num_lods]
        ss = lod_screen_sizes or [1.0, 0.35, 0.14][:num_lods]
        settings_list = []
        for idx in range(num_lods):
            s = u.StaticMeshReductionSettings()
            s.percent_triangles = pcts[idx]
            s.screen_size = ss[idx]
            settings_list.append(s)
        red_opts.reduction_settings = settings_list
        mesh_sub.set_lods(sm, red_opts)
        try:
            sm.set_editor_property("auto_compute_lod_screen_size", False)
        except Exception:
            pass
        mesh_sub.set_lod_screen_sizes(sm, ss)
        cur_ss = [float(x) for x in mesh_sub.get_lod_screen_sizes(sm)]
        if len(cur_ss) > 1 and cur_ss[1] <= 0.001:
            try:
                sm.set_editor_property("auto_compute_lod_screen_size", True)
            except Exception:
                pass

    bs = sm.get_editor_property("body_setup")
    if bs is None:
        sm.create_body_setup()
        bs = sm.get_editor_property("body_setup")
    if solid:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        bs.set_editor_property("double_sided_geometry", False)
    else:
        mesh_sub.remove_collisions(sm)
    for sec in range(sm.get_num_sections(0)):
        mesh_sub.enable_section_collision(sm, bool(solid), 0, sec)

    if not lib.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving {sm.get_path_name()}")

    b = sm.get_bounds()
    o, e = b.origin, b.box_extent
    lod_cnt = int(sm.get_num_lods())
    rec = {
        "package": sm.get_path_name().split(".")[0],
        "nanite": bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled")),
        "num_lods": lod_cnt,
        "tris": [int(sm.get_num_triangles(i)) for i in range(lod_cnt)],
        "lod_screen_sizes": [round(float(x), 3) for x in mesh_sub.get_lod_screen_sizes(sm)],
        "solid": bool(solid),
        "slots": bound,
        "size_cm": [round(2.0 * e.x, 1), round(2.0 * e.y, 1), round(2.0 * e.z, 1)],
    }
    print(f"[MESH] {asset_name} | {json.dumps(rec, ensure_ascii=False)}", flush=True)
    return rec


def main():
    m_void = build_abyss_void_material()
    m_mist = build_abyss_dark_mist_material()
    m_wall_fade = build_abyss_wall_fade_material()

    m_crypt  = must_load("/Game/Dungeons/HedgeMaze/HiddenPassage/Materials/M_HM_HP_CryptArchStone")
    m_gate   = must_load("/Game/Dungeons/HedgeMaze/PlanA22/Materials/M_HM_A22_Ashlar")
    m_forged = must_load("/Game/Dungeons/HedgeMaze/Materials/M_HM_V8_ForgedGothicIron")
    m_rusted = must_load("/Game/Dungeons/HedgeMaze/Materials/M_HM_RustedWroughtIron")
    m_root   = must_load("/Game/Dungeons/HedgeMaze/Materials/M_HM_NordicRoot")

    shaft_slots = {
        "AbyssWallFade": m_wall_fade,
        "CryptArchStone": m_crypt,
        "ForgedGothicIron": m_forged,
        "NordicRoot": m_root,
        "AbyssVoid": m_void,
        "RustedWroughtIron": m_rusted,
    }
    bridge_slots = {
        "CryptArchStone": m_crypt,
        "GateAshlar": m_gate,
        "ForgedGothicIron": m_forged,
        "RustedWroughtIron": m_rusted,
        "AbyssWallFade": m_wall_fade,
        "AbyssVoid": m_void,
    }
    repair_slots = {
        "CryptArchStone": m_crypt,
        "GateAshlar": m_gate,
        "ForgedGothicIron": m_forged,
    }
    mist_slots = {"AbyssDarkMist": m_mist}

    receipt = {
        "materials": [m_void.get_path_name(), m_mist.get_path_name(), m_wall_fade.get_path_name()],
        "meshes": [
            import_mesh(SRC_DIR / "SM_HM_CB_AbyssShaft_5x4.fbx", "SM_HM_CB_AbyssShaft_5x4", shaft_slots, nanite=True, solid=True),
            import_mesh(SRC_DIR / "SM_HM_CB_AbyssShaft_6x4.fbx", "SM_HM_CB_AbyssShaft_6x4", shaft_slots, nanite=True, solid=True),
            import_mesh(SRC_DIR / "SM_HM_CB_BrokenBridge.fbx", "SM_HM_CB_BrokenBridge", bridge_slots, nanite=True, solid=True),
            import_mesh(SRC_DIR / "SM_HM_CB_BridgeRepairSpan.fbx", "SM_HM_CB_BridgeRepairSpan", repair_slots, nanite=False, solid=True, num_lods=3, lod_screen_sizes=[1.0, 0.35, 0.14]),
            import_mesh(SRC_DIR / "SM_HM_CB_AbyssMist_5x4.fbx", "SM_HM_CB_AbyssMist_5x4", mist_slots, nanite=False, solid=False),
            import_mesh(SRC_DIR / "SM_HM_CB_AbyssMist_6x4.fbx", "SM_HM_CB_AbyssMist_6x4", mist_slots, nanite=False, solid=False),
        ],
    }
    RECEIPT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print("HEDGEMAZE_CURSED_BRIDGE_UE5_IMPORT_OK", str(RECEIPT), flush=True)


if __name__ == "__main__":
    main()
