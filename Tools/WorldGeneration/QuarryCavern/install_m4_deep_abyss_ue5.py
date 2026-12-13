"""UE 5.8 Headless (-NullRHI) Importer for M4 24m Bottomless Abyss Overhaul.

1. Builds dedicated SM6 translucent DepthFade swirling mist material:
     /Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_M4_AbyssDepthMist
   (Leaves legacy M_CAV_AbyssMist untouched for older scenes!)
2. Re-imports all 4 updated M4 meshes cleanly:
     - SM_CAV_T_M4_Shell     (Nanite=True, ComplexCol, M_CAV_VDB_TriplanarKarst)
     - SM_CAV_T_M4_Terrain   (Nanite=True, ComplexCol, M_CAV_R10_MineFloor)
     - SM_CAV_T_M4_Kit       (Nanite=True, ComplexCol, 4 verified M4 material slots)
     - SM_CAV_T_M4_AbyssMist (Nanite=False [Translucent], NoCollision, M_CAV_M4_AbyssDepthMist)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

V2_SRC  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/RoomsV2")
RECEIPT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/BridgeSign/ue5_m4_deep_abyss_receipt.json")

DST_MESH = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes"
DST_MAT  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials"

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
mat_lib  = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    obj = lib.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Failed to load UE asset: {path}")
    return obj


def build_abyss_depth_mist_material() -> u.Material:
    mat_path = f"{DST_MAT}/M_CAV_M4_AbyssDepthMist"
    if lib.does_asset_exist(mat_path):
        mat = must_load(mat_path)
    else:
        mat = tools.create_asset("M_CAV_M4_AbyssDepthMist", DST_MAT, u.Material, u.MaterialFactoryNew())
    if mat is None:
        raise RuntimeError(f"Failed creating {mat_path}")

    mat_lib.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", False)
    try:
        mat.set_editor_property("used_with_nanite", False)
    except Exception:
        pass
    try:
        mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    except Exception:
        pass

    n_wp = mat_lib.create_material_expression(mat, u.MaterialExpressionWorldPosition, -860, -180)
    n_t  = mat_lib.create_material_expression(mat, u.MaterialExpressionTime, -860, -20)
    n_vc = mat_lib.create_material_expression(mat, u.MaterialExpressionVertexColor, -860, 140)

    # Custom SM6 HLSL: 2-octave slow swirling subterranean mist + vertical tint/density gradient
    n_cust = mat_lib.create_material_expression(mat, u.MaterialExpressionCustom, -520, -60)
    n_cust.set_editor_property("description", "M4_AbyssParallaxMist_SM6")
    n_cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    n_cust.set_editor_property("code", r'''
float ph = VC.b * 19.37;
float2 uv1 = P.xy * 0.0020 + float2(T * 0.030 + ph, -T * 0.020 + ph * 0.7);
float2 uv2 = P.xy * 0.0046 + float2(-T * 0.022 - ph * 0.5, T * 0.028 + ph * 1.3);
float w1 = 0.5 + 0.25 * sin(uv1.x * 3.1 + sin(uv1.y * 2.4)) + 0.25 * cos(uv1.y * 2.9 - cos(uv1.x * 2.2));
float w2 = 0.5 + 0.25 * sin(uv2.x * 4.3 - uv2.y * 2.7) + 0.25 * cos(uv2.y * 3.8 + uv2.x * 3.1);
float mistNoise = saturate(w1 * 0.62 + w2 * 0.38);

// Subtle moody dark-slate subterranean air haze (NEVER brighter than lit rock!) grading into abyssal void!
float3 upperMistCol = float3(0.0042, 0.0066, 0.0102) * (0.68 + 0.64 * mistNoise);
float3 deepVoidCol  = float3(0.0002, 0.0004, 0.0007);
float3 col = lerp(deepVoidCol, upperMistCol, pow(saturate(VC.g), 1.25));

// Organic vapor variation on upper strata; near-solid extinction on deepest void stratum
float densityMod = lerp(1.0, 0.55 + 0.70 * mistNoise, saturate(VC.g));
float op = saturate(VC.r * densityMod);
return float4(col, op);
''')

    in_p = u.CustomInput()
    in_p.set_editor_property("input_name", "P")
    in_t = u.CustomInput()
    in_t.set_editor_property("input_name", "T")
    in_vc = u.CustomInput()
    in_vc.set_editor_property("input_name", "VC")
    n_cust.set_editor_property("inputs", [in_p, in_t, in_vc])

    mat_lib.connect_material_expressions(n_wp, "", n_cust, "P")
    mat_lib.connect_material_expressions(n_t,  "", n_cust, "T")
    mat_lib.connect_material_expressions(n_vc, "", n_cust, "VC")

    # Split RGB -> Emissive, A -> DepthFade -> Opacity!
    n_rgb = mat_lib.create_material_expression(mat, u.MaterialExpressionComponentMask, -260, -140)
    n_rgb.set_editor_property("r", True)
    n_rgb.set_editor_property("g", True)
    n_rgb.set_editor_property("b", True)
    n_rgb.set_editor_property("a", False)
    mat_lib.connect_material_expressions(n_cust, "", n_rgb, "")
    mat_lib.connect_material_property(n_rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    n_a = mat_lib.create_material_expression(mat, u.MaterialExpressionComponentMask, -260, 40)
    n_a.set_editor_property("r", False)
    n_a.set_editor_property("g", False)
    n_a.set_editor_property("b", False)
    n_a.set_editor_property("a", True)
    mat_lib.connect_material_expressions(n_cust, "", n_a, "")

    # Depth-adaptive FadeDistance: 440cm feathery dissolve on upper cliff-adjacent layers, 160cm on bottom layer
    n_f_lo = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -520, 220)
    n_f_lo.set_editor_property("r", 160.0)
    n_f_hi = mat_lib.create_material_expression(mat, u.MaterialExpressionConstant, -520, 300)
    n_f_hi.set_editor_property("r", 440.0)
    n_lerp = mat_lib.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -280, 220)
    assert mat_lib.connect_material_expressions(n_f_lo, "", n_lerp, "A"), "Lerp A connect failed"
    assert mat_lib.connect_material_expressions(n_f_hi, "", n_lerp, "B"), "Lerp B connect failed"
    assert mat_lib.connect_material_expressions(n_vc,   "G", n_lerp, "Alpha"), "Lerp Alpha connect failed"

    # UE 5.8 DepthFade pin is "Opacity" (NOT "InOpacity"!) — assert every connection!
    n_df = mat_lib.create_material_expression(mat, u.MaterialExpressionDepthFade, -40, 80)
    assert mat_lib.connect_material_expressions(n_a,    "", n_df, "Opacity"), "DepthFade Opacity connect failed"
    assert mat_lib.connect_material_expressions(n_lerp, "", n_df, "FadeDistance"), "DepthFade FadeDistance connect failed"
    assert mat_lib.connect_material_property(n_df, "", u.MaterialProperty.MP_OPACITY), "MP_OPACITY connect failed"

    mat_lib.recompile_material(mat)
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {mat_path}")
    print(f"[MAT] {mat_path} compiled & saved (Translucent Unlit + DepthFade 140..380cm)", flush=True)
    return mat


def import_mesh(fbx_path: Path, asset_name: str, slot_map: dict, nanite: bool, solid: bool) -> dict:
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
            ns.set_editor_property("fallback_percent_triangles", 1.0)
            ns.set_editor_property("explicit_tangents", True)
        except Exception:
            pass
    sm.set_editor_property("nanite_settings", ns)

    bs = sm.get_editor_property("body_setup")
    if bs is None:
        sm.create_body_setup()
        bs = sm.get_editor_property("body_setup")
    if solid:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        bs.set_editor_property("double_sided_geometry", False)
    else:
        try:
            mesh_sub.remove_collisions(sm)
        except Exception:
            pass
    for sec in range(sm.get_num_sections(0)):
        try:
            mesh_sub.enable_section_collision(sm, bool(solid), 0, sec)
        except Exception:
            pass

    if not lib.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving {sm.get_path_name()}")

    b = sm.get_bounds()
    o, e = b.origin, b.box_extent
    rec = {
        "package": sm.get_path_name().split(".")[0],
        "tris": int(sm.get_num_triangles(0)),
        "nanite": bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled")),
        "solid": bool(solid),
        "slots": bound,
        "bounds_min_cm": [round(o.x - e.x, 2), round(o.y - e.y, 2), round(o.z - e.z, 2)],
        "bounds_max_cm": [round(o.x + e.x, 2), round(o.y + e.y, 2), round(o.z + e.z, 2)],
    }
    print(f"[MESH] {asset_name} | {json.dumps(rec, ensure_ascii=False)}", flush=True)
    return rec


def main():
    t0 = time.time()
    print("=== START install_m4_deep_abyss_ue5.py ===", flush=True)

    m_mist = build_abyss_depth_mist_material()
    m_vdb  = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/VDB_CavernShell/Materials/M_CAV_VDB_TriplanarKarst")
    m_flr  = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineFloor")
    m_kit  = {
        "MineRock":  must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineWallRock"),
        "DarkWood":  must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineWeatheredOak"),
        "DeckPlank": must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineDeckPlank"),
        "ScaleIron": must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_M13M16_RustedCastIron"),
    }

    r_shell   = import_mesh(V2_SRC / "SM_CAV_T_M4_Shell.fbx",     "SM_CAV_T_M4_Shell",     {"*": m_vdb},  nanite=True,  solid=True)
    r_terrain = import_mesh(V2_SRC / "SM_CAV_T_M4_Terrain.fbx",   "SM_CAV_T_M4_Terrain",   {"*": m_flr},  nanite=True,  solid=True)
    r_kit     = import_mesh(V2_SRC / "SM_CAV_T_M4_Kit.fbx",       "SM_CAV_T_M4_Kit",       m_kit,         nanite=True,  solid=True)
    r_mist    = import_mesh(V2_SRC / "SM_CAV_T_M4_AbyssMist.fbx", "SM_CAV_T_M4_AbyssMist", {"*": m_mist}, nanite=False, solid=False)

    rec = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "mist_material": m_mist.get_path_name().split(".")[0],
        "shell": r_shell,
        "terrain": r_terrain,
        "kit": r_kit,
        "abyss_mist": r_mist,
    }
    RECEIPT.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"=== DONE install_m4_deep_abyss_ue5.py in {rec['elapsed_sec']}s ===", flush=True)


if __name__ == "__main__":
    main()
