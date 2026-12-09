"""UE 5.8 Headless (-NullRHI) Importer & Material Authoring for Random Event: 「矿灯暗号 (lanternCode)」

Imports into permanent Always-Cook /Game/Dungeons/UniversalEvents/MineEvents/:
  - Textures/T_CAV_LanternCode_BC   (2048px sRGB BaseColor)
  - Textures/T_CAV_LanternCode_ORM  (2048px Linear Masks: R=AO, G=Roughness, B=Metallic)
  - Textures/T_CAV_LanternCode_N    (2048px DirectX Normalmap)
  - Materials/M_CAV_LanternCode_Body (Nanite ON, physical PBR calibration matching prop-color-contrast-standard)
  - Materials/M_CAV_LanternCode_Lens (Nanite ON, identical PBR + per-pixel amber chroma-masked HLSL
                                      '· · · —' 3-short-1-long Morse signal pulse gated by ScalarParameter 'SignalActive')
  - Meshes/SM_DungeonEvent_LanternCode (Nanite ON, 4-hull convex collision, 2 slots, verified UE-vs-Blender bounds <= 1.5 cm)
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/LanternCode")
TEX_DIR = SRC_DIR / "Textures"
FBX_PATH = SRC_DIR / "SM_DungeonEvent_LanternCode.fbx"
META_PATH = SRC_DIR / "lantern_code_metadata.json"

DST_TEX = "/Game/Dungeons/UniversalEvents/MineEvents/Textures"
DST_MAT = "/Game/Dungeons/UniversalEvents/MineEvents/Materials"
DST_MESH = "/Game/Dungeons/UniversalEvents/MineEvents/Meshes"

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
ed = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)

BODY_ALBEDO_HLSL = r'''
// Calibrate Meshy BaseColor to Quarry Cavern dark damp oak, soot-blackened iron, & wet quarry stone
// while preserving crisp white chalk legibility on the signal code slate (prop-color-contrast-standard).
float luma = dot(BaseCol, float3(0.2126, 0.7152, 0.0722));
float chalkMask = smoothstep(0.50, 0.78, luma) * (1.0 - smoothstep(0.06, 0.18, abs(BaseCol.r - BaseCol.b)));
float3 darkened = pow(max(BaseCol, float3(0.0005, 0.0005, 0.0005)), 1.26) * float3(0.68, 0.64, 0.59);
return lerp(darkened, BaseCol * 0.88, chalkMask * 0.65);
'''

LENS_ALBEDO_HLSL = r'''
// Slot 1 covers ONLY the circular Fresnel glass disc (+ tiny black iron rim edge).
// Masking purely by luma cleanly separates 100% of the glass bullseye (including bright cream center!)
// from the dark iron bezel (luma < 0.13), so SignalActive == 0 turns the ENTIRE lens into unlit dark smoky glass!
float luma = dot(BaseCol, float3(0.2126, 0.7152, 0.0722));
float glassMask = smoothstep(0.13, 0.28, luma);
float3 bodyDark = pow(max(BaseCol, float3(0.0005, 0.0005, 0.0005)), 1.26) * float3(0.68, 0.64, 0.59);
float3 unlitGlass = float3(0.065, 0.052, 0.036) * (0.45 + 0.55 * luma);
float3 litGlass = float3(0.95, 0.72, 0.34) * (0.45 + 0.55 * luma);
float3 glassCol = lerp(unlitGlass, litGlass, saturate(SignalActive));
return lerp(bodyDark, glassCol, glassMask);
'''

MORSE_PULSE_HLSL = r'''
// 3-short-1-long ('· · · —') miner lantern Morse cycle (total cycle = 4.6 s)
float t = fmod(TimeSec, 4.6);
float d1 = smoothstep(0.05, 0.14, t) * (1.0 - smoothstep(0.36, 0.48, t));
float d2 = smoothstep(0.68, 0.77, t) * (1.0 - smoothstep(0.99, 1.11, t));
float d3 = smoothstep(1.31, 1.40, t) * (1.0 - smoothstep(1.62, 1.74, t));
float lng = smoothstep(2.02, 2.16, t) * (1.0 - smoothstep(3.12, 3.32, t));
float pulse = max(max(d1, d2), max(d3, lng));
float level = lerp(0.30, 1.0, pulse) * saturate(SignalActive);
float luma = dot(BaseCol, float3(0.2126, 0.7152, 0.0722));
float glassMask = smoothstep(0.13, 0.28, luma);
float3 warmAmber = lerp(float3(1.0, 0.48, 0.08), float3(1.0, 0.78, 0.30), pulse);
return warmAmber * (0.40 + 0.60 * luma) * (level * glassMask * 3.6);
'''


def import_texture(src_file: Path, asset_name: str, is_srgb: bool, compression: u.TextureCompressionSettings) -> u.Texture2D:
    lib.make_directory(DST_TEX)
    task = u.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = DST_TEX
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = True
    tools.import_asset_tasks([task])

    full_path = f"{DST_TEX}/{asset_name}"
    tex = u.load_asset(full_path)
    if not tex:
        raise RuntimeError(f"Failed importing texture {full_path}")
    tex.set_editor_property("srgb", is_srgb)
    tex.set_editor_property("compression_settings", compression)
    tex.set_editor_property("max_texture_size", 2048)
    lib.save_loaded_asset(tex, False)
    return tex


def make_or_replace_material(name: str) -> u.Material:
    lib.make_directory(DST_MAT)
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
    return mat


def wire_common_pbr(mat: u.Material, tex_bc: u.Texture2D, tex_orm: u.Texture2D, tex_n: u.Texture2D, connect_bc: bool = True):
    n_bc = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, -280)
    n_bc.texture = tex_bc
    n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR

    n_orm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, 40)
    n_orm.texture = tex_orm
    n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS

    n_nrm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, 340)
    n_nrm.texture = tex_n
    n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL

    # Subtle physical roughness floor (avoid artificial mirror gloss) while preserving iron vs wood contrast
    n_r_clamp = ed.create_material_expression(mat, u.MaterialExpressionClamp, -280, 60)
    n_r_clamp.set_editor_property("min_default", 0.32)
    n_r_clamp.set_editor_property("max_default", 0.94)
    ed.connect_material_expressions(n_orm, "G", n_r_clamp, "")

    if connect_bc:
        n_cal = ed.create_material_expression(mat, u.MaterialExpressionCustom, -240, -280)
        n_cal.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
        n_cal.set_editor_property("description", "LanternCodeBodyAlbedoCal")
        n_cal.set_editor_property("code", BODY_ALBEDO_HLSL)
        inp_c = u.CustomInput()
        inp_c.set_editor_property("input_name", "BaseCol")
        n_cal.set_editor_property("inputs", [inp_c])
        ed.connect_material_expressions(n_bc, "RGB", n_cal, "BaseCol")
        ed.connect_material_property(n_cal, "", u.MaterialProperty.MP_BASE_COLOR)

    ed.connect_material_property(n_orm, "B", u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(n_r_clamp, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(n_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(n_nrm, "RGB", u.MaterialProperty.MP_NORMAL)
    return n_bc, n_orm, n_nrm


def build_materials(tex_bc: u.Texture2D, tex_orm: u.Texture2D, tex_n: u.Texture2D):
    # 1) Body Material
    mat_body = make_or_replace_material("M_CAV_LanternCode_Body")
    wire_common_pbr(mat_body, tex_bc, tex_orm, tex_n, connect_bc=True)
    ed.recompile_material(mat_body)
    lib.save_loaded_asset(mat_body, False)

    # 2) Lens Material (exact same calibrated PBR + dark smoky unlit glass when SignalActive==0 + HLSL 3-short-1-long Morse pulse)
    mat_lens = make_or_replace_material("M_CAV_LanternCode_Lens")
    n_bc, _, _ = wire_common_pbr(mat_lens, tex_bc, tex_orm, tex_n, connect_bc=False)

    n_time = ed.create_material_expression(mat_lens, u.MaterialExpressionTime, -620, 620)
    n_active = ed.create_material_expression(mat_lens, u.MaterialExpressionScalarParameter, -620, 740)
    n_active.set_editor_property("parameter_name", "SignalActive")
    n_active.set_editor_property("default_value", 1.0)

    n_lens_bc = ed.create_material_expression(mat_lens, u.MaterialExpressionCustom, -240, -280)
    n_lens_bc.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_lens_bc.set_editor_property("description", "LanternCodeLensAlbedo")
    n_lens_bc.set_editor_property("code", LENS_ALBEDO_HLSL)
    la_c = u.CustomInput(); la_c.set_editor_property("input_name", "BaseCol")
    la_a = u.CustomInput(); la_a.set_editor_property("input_name", "SignalActive")
    n_lens_bc.set_editor_property("inputs", [la_c, la_a])
    ed.connect_material_expressions(n_bc, "RGB", n_lens_bc, "BaseCol")
    ed.connect_material_expressions(n_active, "", n_lens_bc, "SignalActive")
    ed.connect_material_property(n_lens_bc, "", u.MaterialProperty.MP_BASE_COLOR)

    n_custom = ed.create_material_expression(mat_lens, u.MaterialExpressionCustom, -240, 620)
    n_custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_custom.set_editor_property("description", "LanternCodeMorsePulse")
    n_custom.set_editor_property("code", MORSE_PULSE_HLSL)

    inp_t = u.CustomInput()
    inp_t.set_editor_property("input_name", "TimeSec")
    inp_a = u.CustomInput()
    inp_a.set_editor_property("input_name", "SignalActive")
    inp_c = u.CustomInput()
    inp_c.set_editor_property("input_name", "BaseCol")
    n_custom.set_editor_property("inputs", [inp_t, inp_a, inp_c])

    ed.connect_material_expressions(n_time, "", n_custom, "TimeSec")
    ed.connect_material_expressions(n_active, "", n_custom, "SignalActive")
    ed.connect_material_expressions(n_bc, "RGB", n_custom, "BaseCol")
    ed.connect_material_property(n_custom, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    ed.recompile_material(mat_lens)
    lib.save_loaded_asset(mat_lens, False)
    return mat_body, mat_lens


def import_mesh(mat_body: u.Material, mat_lens: u.Material) -> u.StaticMesh:
    lib.make_directory(DST_MESH)
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

    sm = opts.static_mesh_import_data
    sm.combine_meshes = True
    sm.auto_generate_collision = (mesh_sub is None)
    sm.generate_lightmap_u_vs = False
    sm.remove_degenerates = True
    sm.build_nanite = True
    sm.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    sm.vertex_color_import_option = u.VertexColorImportOption.IGNORE
    sm.convert_scene = True
    sm.force_front_x_axis = False

    task = u.AssetImportTask()
    task.filename = str(FBX_PATH)
    task.destination_path = DST_MESH
    task.destination_name = "SM_DungeonEvent_LanternCode"
    task.replace_existing = True
    task.replace_existing_settings = True
    task.automated = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    full_path = f"{DST_MESH}/SM_DungeonEvent_LanternCode"
    mesh = u.load_asset(full_path)
    if not mesh:
        raise RuntimeError(f"Failed importing mesh {full_path}")

    # Assign 2 clean materials by slot name
    mats = mesh.get_editor_property("static_materials")
    for idx, slot in enumerate(mats):
        sname = str(slot.material_slot_name)
        if "Lens" in sname or idx == 1:
            mesh.set_material(idx, mat_lens)
        else:
            mesh.set_material(idx, mat_body)

    # Enable Nanite (195k tris -> ideal UE5 Nanite hero prop with explicit tangents!)
    ns = mesh.get_editor_property("nanite_settings").copy()
    ns.enabled = True
    ns.explicit_tangents = True
    ns.generate_fallback = u.NaniteGenerateFallback.ENABLED
    ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
    ns.fallback_percent_triangles = 1.0
    mesh.set_editor_property("nanite_settings", ns)
    if hasattr(u, "PlazaInstanceTools"):
        u.PlazaInstanceTools.build_nanite_data(mesh)

    # Generate crisp 4-hull simple convex collision (works even in -NullRHI via new_object fallback!)
    sm_sub = mesh_sub or u.new_object(u.StaticMeshEditorSubsystem)
    sm_sub.remove_collisions(mesh)
    sm_sub.set_convex_decomposition_collisions(mesh, 4, 16, 50000)
    bs = mesh.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
    lib.save_loaded_asset(mesh, False)
    return mesh


def main():
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    tex_bc = import_texture(TEX_DIR / "T_CAV_LanternCode_BC.png", "T_CAV_LanternCode_BC", True, u.TextureCompressionSettings.TC_DEFAULT)
    tex_orm = import_texture(TEX_DIR / "T_CAV_LanternCode_ORM.png", "T_CAV_LanternCode_ORM", False, u.TextureCompressionSettings.TC_MASKS)
    tex_n = import_texture(TEX_DIR / "T_CAV_LanternCode_N.png", "T_CAV_LanternCode_N", False, u.TextureCompressionSettings.TC_NORMALMAP)

    mat_body, mat_lens = build_materials(tex_bc, tex_orm, tex_n)
    mesh = import_mesh(mat_body, mat_lens)

    bb = mesh.get_bounding_box()
    ue_min = [round(float(bb.min.x), 2), round(float(bb.min.y), 2), round(float(bb.min.z), 2)]
    ue_max = [round(float(bb.max.x), 2), round(float(bb.max.y), 2), round(float(bb.max.z), 2)]
    ue_ext = [round(float(bb.max.x - bb.min.x), 2), round(float(bb.max.y - bb.min.y), 2), round(float(bb.max.z - bb.min.z), 2)]
    bl_ext = meta["extent_cm"]
    max_diff = max(abs(ue_ext[i] - bl_ext[i]) for i in range(3))

    report = {
        "mesh": f"{DST_MESH}/SM_DungeonEvent_LanternCode",
        "nanite": bool(mesh.get_editor_property("nanite_settings").enabled),
        "num_materials": len(mesh.get_editor_property("static_materials")),
        "ue_min_cm": ue_min,
        "ue_max_cm": ue_max,
        "ue_ext_cm": ue_ext,
        "blender_ext_cm": bl_ext,
        "max_bound_diff_cm": round(max_diff, 3),
        "lens_center_cm": meta["lens_center_cm"],
        "bounds_pass": max_diff <= 1.5,
    }
    print("IMPORT_LANTERN_JSON:" + json.dumps(report, ensure_ascii=False))
    if not report["bounds_pass"]:
        raise RuntimeError(f"UE vs Blender bounds mismatch > 1.5 cm: {report}")


if __name__ == "__main__":
    main()
