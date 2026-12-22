"""UE 5.8 V2 importer & cold-verification audit for HedgeMaze Exclusive Event #17:
  「枯树悬灯石槽 · Withered Lantern Trough (`witheredLanternTrough`)」
  Upgrade: Translucent frosted Gothic lantern glass + eerie ghostly cyan interior spirit-flame & glow!

Reuses existing streaming textures (+0 MB texture VRAM!) under /Game/Dungeons/HedgeMaze/WitheredLanternTrough/:
  - Materials/M_HM_WLT_Trough        (SM6 Opaque Nanite PBR + subtle inner lantern iron cyan bounce)
  - Materials/M_HM_WLT_LanternGlass  (SM6 Translucent TLM_SURFACE Fresnel frosted glass + eerie cyan scatter glow)
  - Materials/M_HM_WLT_LanternCore   (SM6 Translucent Unlit soft-edge ghostly cyan spirit-flame with GPU WPO drift)
  - Meshes/SM_HM_WLT_Trough          (Nanite ON, carved 6-window open Gothic iron lantern + dark inner cavity + candle cup, 2 KBoxElems)
  - Meshes/SM_HM_WLT_LanternGlass    (Non-Nanite, NoCollision, precision-fitted 6-pane frosted glass sleeve)
  - Meshes/SM_HM_WLT_LanternCore     (Non-Nanite, NoCollision, suspended ghostly cyan spirit flame core)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261221-WitheredLanternTrough")
MANIFEST_PATH = PROD_DIR / "ue_export_manifest_v2.json"
RECEIPT_PATH = PROD_DIR / "ue5_import_receipt_v2.json"

DST_ROOT = "/Game/Dungeons/HedgeMaze/WitheredLanternTrough"
DST_TEX = f"{DST_ROOT}/Textures"
DST_MAT = f"{DST_ROOT}/Materials"
DST_MESH = f"{DST_ROOT}/Meshes"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
ATS = u.AssetToolsHelpers.get_asset_tools()
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def save_asset_strict(asset, pkg_path: str):
    asset.modify()
    ok1 = EAL.save_loaded_asset(asset, False)
    pkg = asset.get_outer()
    ok2 = u.EditorLoadingAndSavingUtils.save_packages([pkg], False) if pkg else False
    if not (ok1 or ok2):
        raise RuntimeError(f"Failed to save package to disk: {pkg_path} (eal={ok1}, elsu={ok2})")


def wire(src, src_pin: str, dst, dst_pin: str):
    if not MEL.connect_material_expressions(src, src_pin, dst, dst_pin):
        raise RuntimeError(f"Failed wiring {src.get_name()}.{src_pin} -> {dst.get_name()}.{dst_pin}")


def wire_prop(src, src_pin: str, prop):
    if not MEL.connect_material_property(src, src_pin, prop):
        raise RuntimeError(f"Failed wiring {src.get_name()}.{src_pin} -> {prop}")


def expr(mat, cls, x: int, y: int, **props):
    e = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def const_f(mat, val: float, x: int, y: int):
    return expr(mat, u.MaterialExpressionConstant, x, y, r=float(val))


def const_3(mat, r: float, g: float, b: float, x: int, y: int):
    return expr(mat, u.MaterialExpressionConstant3Vector, x, y, constant=u.LinearColor(r, g, b, 1.0))


def binop(mat, cls, a, b, x: int, y: int, a_pin: str = "", b_pin: str = ""):
    n = MEL.create_material_expression(mat, cls, x, y)
    wire(a, a_pin, n, "A")
    wire(b, b_pin, n, "B")
    return n


def lerp_node(mat, a, b, alpha, x: int, y: int, a_pin: str = "", b_pin: str = "", alpha_pin: str = ""):
    n = MEL.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, x, y)
    wire(a, a_pin, n, "A")
    wire(b, b_pin, n, "B")
    wire(alpha, alpha_pin, n, "Alpha")
    return n


def load_or_create_clean_material(mat_name: str):
    pkg = f"{DST_MAT}/{mat_name}"
    mat = u.load_asset(pkg) or EAL.load_asset(pkg)
    if mat:
        MEL.delete_all_material_expressions(mat)
    else:
        mat = ATS.create_asset(mat_name, DST_MAT, u.Material, u.MaterialFactoryNew())
        MEL.delete_all_material_expressions(mat)
    return mat, pkg


def make_eerie_pulse(mat, x0: int, y0: int):
    """Zero-CPU eerie ghostly cyan breathing pulse: 0.86 + 0.09*sin(t*1.7) + 0.05*sin(t*4.1 + 1.3)."""
    n_time = expr(mat, u.MaterialExpressionTime, x0, y0)
    n_t1 = binop(mat, u.MaterialExpressionMultiply, n_time, const_f(mat, 0.271, x0, y0 + 90), x0 + 180, y0)
    n_s1 = expr(mat, u.MaterialExpressionSine, x0 + 340, y0)
    wire(n_t1, "", n_s1, "")
    n_a1 = binop(mat, u.MaterialExpressionMultiply, n_s1, const_f(mat, 0.09, x0 + 340, y0 + 90), x0 + 500, y0)

    n_t2 = binop(mat, u.MaterialExpressionMultiply, n_time, const_f(mat, 0.653, x0, y0 + 220), x0 + 180, y0 + 190)
    n_t2p = binop(mat, u.MaterialExpressionAdd, n_t2, const_f(mat, 0.207, x0 + 180, y0 + 280), x0 + 340, y0 + 190)
    n_s2 = expr(mat, u.MaterialExpressionSine, x0 + 500, y0 + 190)
    wire(n_t2p, "", n_s2, "")
    n_a2 = binop(mat, u.MaterialExpressionMultiply, n_s2, const_f(mat, 0.05, x0 + 500, y0 + 280), x0 + 660, y0 + 190)

    n_b1 = binop(mat, u.MaterialExpressionAdd, const_f(mat, 0.86, x0 + 500, y0 - 80), n_a1, x0 + 680, y0)
    return binop(mat, u.MaterialExpressionAdd, n_b1, n_a2, x0 + 840, y0 + 80)


def build_trough_material_v2(tex_bc, tex_n, tex_orm):
    """SM6 Opaque Nanite PBR + subtle eerie cyan inner-cavity rim bounce (VC.R strictly on lantern inner cavity)."""
    mat, pkg = load_or_create_clean_material("M_HM_WLT_Trough")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("tangent_space_normal", True)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_nanite", True)

    n_bc = expr(mat, u.MaterialExpressionTextureSample, -1000, -300, texture=tex_bc, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    p_mul = expr(mat, u.MaterialExpressionScalarParameter, -760, -380, parameter_name="AlbedoMul", default_value=0.88)
    n_mul = binop(mat, u.MaterialExpressionMultiply, n_bc, p_mul, -520, -300, a_pin="RGB")
    wire_prop(n_mul, "", u.MaterialProperty.MP_BASE_COLOR)

    n_orm = expr(mat, u.MaterialExpressionTextureSample, -1000, -20, texture=tex_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    wire_prop(n_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    wire_prop(n_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
    wire_prop(n_orm, "B", u.MaterialProperty.MP_METALLIC)

    n_n = expr(mat, u.MaterialExpressionTextureSample, -1000, 260, texture=tex_n, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    wire_prop(n_n, "RGB", u.MaterialProperty.MP_NORMAL)

    # Subtle cyan bounce inside carved iron lantern cavity (VC.R = 0 everywhere outside!)
    n_vc = expr(mat, u.MaterialExpressionVertexColor, -980, 560)
    n_pulse = make_eerie_pulse(mat, -1100, 740)
    p_en = expr(mat, u.MaterialExpressionScalarParameter, -460, 520, parameter_name="GlowEnabled", default_value=1.0)
    p_bi = expr(mat, u.MaterialExpressionScalarParameter, -460, 600, parameter_name="BounceIntensity", default_value=1.05)
    p_col = expr(mat, u.MaterialExpressionVectorParameter, -460, 700, parameter_name="GlowColor", default_value=u.LinearColor(0.08, 0.92, 0.84, 1.0))

    n_v_p = binop(mat, u.MaterialExpressionMultiply, n_vc, n_pulse, -260, 560, a_pin="R")
    n_s = binop(mat, u.MaterialExpressionMultiply, p_en, p_bi, -260, 660)
    n_tot = binop(mat, u.MaterialExpressionMultiply, n_v_p, n_s, -80, 600)
    n_em = binop(mat, u.MaterialExpressionMultiply, n_tot, p_col, 100, 640, b_pin="RGB")
    wire_prop(n_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    save_asset_strict(mat, pkg)
    print(f"[MAT] {pkg} opaque nanite=True exprs={MEL.get_num_material_expressions(mat)}", flush=True)
    return mat


def build_translucent_lantern_glass_material():
    """SM6 Translucent TLM_SURFACE Fresnel frosted Gothic lantern glass emitting eerie cyan glow (+0 MB VRAM!).
    - Crystal semi-transparent center (Opacity ~ 0.24) so the inner iron cage, candle dish & ghostly cyan flame are clearly visible!
    - Grazing Fresnel rim thickens to ~0.76 with real PBR glass reflections + weathered grime near iron mullions!
    - Soft ghostly cyan scatter emissive (GlowEnabled / GlowIntensity / GlowColor parameters exposed).
    """
    mat, pkg = load_or_create_clean_material("M_HM_WLT_LanternGlass")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_nanite", False)

    vc = expr(mat, u.MaterialExpressionVertexColor, -1180, -140)
    fres = expr(mat, u.MaterialExpressionFresnel, -1180, 120, exponent=2.8, base_reflect_fraction=0.04)

    # BaseColor: pale dusty cyan-tinted antique glass darkened subtly near mullion edges (VC.G)
    c_clean = const_3(mat, 0.28, 0.72, 0.70, -960, -340)
    c_soot = const_3(mat, 0.08, 0.18, 0.17, -960, -220)
    n_bc = lerp_node(mat, c_clean, c_soot, vc, -680, -280, alpha_pin="G")
    wire_prop(n_bc, "", u.MaterialProperty.MP_BASE_COLOR)

    wire_prop(const_f(mat, 0.0, -520, -120), "", u.MaterialProperty.MP_METALLIC)
    wire_prop(const_f(mat, 0.68, -520, -40), "", u.MaterialProperty.MP_SPECULAR)

    # Roughness: 0.20 glossy antique pane center -> 0.54 dusty mullion edge
    n_rough = lerp_node(mat, const_f(mat, 0.20, -960, -40), const_f(mat, 0.54, -960, 40), vc, -680, 0, alpha_pin="G")
    wire_prop(n_rough, "", u.MaterialProperty.MP_ROUGHNESS)

    # Opacity: 0.22 straight-on clear semi-transparent + 0.52 Fresnel rim + 0.16 mullion grime -> [0.22..0.82]
    n_op_f = binop(mat, u.MaterialExpressionMultiply, fres, const_f(mat, 0.52, -960, 220), -760, 160)
    n_op_g = binop(mat, u.MaterialExpressionMultiply, vc, const_f(mat, 0.16, -960, 320), -760, 280, a_pin="G")
    n_op_1 = binop(mat, u.MaterialExpressionAdd, const_f(mat, 0.22, -760, 80), n_op_f, -560, 140)
    n_op_2 = binop(mat, u.MaterialExpressionAdd, n_op_1, n_op_g, -380, 200)
    n_op_sat = expr(mat, u.MaterialExpressionSaturate, -220, 200)
    wire(n_op_2, "", n_op_sat, "")
    n_op_cap = binop(mat, u.MaterialExpressionMultiply, n_op_sat, const_f(mat, 0.84, -220, 300), -60, 200)
    wire_prop(n_op_cap, "", u.MaterialProperty.MP_OPACITY)

    # Emissive: haunting ghostly cyan frosted-glass scatter (stronger at candle heart VC.R & Fresnel grazing glass edge)
    n_pulse = make_eerie_pulse(mat, -1240, 520)
    n_f_boost = binop(mat, u.MaterialExpressionAdd, const_f(mat, 0.45, -760, 420), binop(mat, u.MaterialExpressionMultiply, fres, const_f(mat, 0.65, -960, 460), -760, 480), -560, 440)
    n_em_h = binop(mat, u.MaterialExpressionMultiply, vc, n_f_boost, -380, 440, a_pin="R")
    n_em_p = binop(mat, u.MaterialExpressionMultiply, n_em_h, n_pulse, -200, 480)

    p_en = expr(mat, u.MaterialExpressionScalarParameter, -380, 620, parameter_name="GlowEnabled", default_value=1.0)
    p_int = expr(mat, u.MaterialExpressionScalarParameter, -380, 700, parameter_name="GlowIntensity", default_value=1.55)
    p_col = expr(mat, u.MaterialExpressionVectorParameter, -380, 800, parameter_name="GlowColor", default_value=u.LinearColor(0.08, 0.94, 0.86, 1.0))

    n_ei = binop(mat, u.MaterialExpressionMultiply, p_en, p_int, -180, 660)
    n_es = binop(mat, u.MaterialExpressionMultiply, n_em_p, n_ei, 0, 540)
    n_em = binop(mat, u.MaterialExpressionMultiply, n_es, p_col, 180, 620, b_pin="RGB")
    wire_prop(n_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    save_asset_strict(mat, pkg)
    print(f"[MAT] {pkg} translucent TLM_SURFACE nanite=False exprs={MEL.get_num_material_expressions(mat)}", flush=True)
    return mat


def build_cyan_spirit_core_material():
    """SM6 Translucent Unlit ghostly cyan spirit-flame suspended inside the lantern (+0 MB VRAM, 0 CPU Tick!).
    Soft Fresnel edge fade + dual-sine breathing glow + gentle GPU WPO spectral flame flicker.
    """
    mat, pkg = load_or_create_clean_material("M_HM_WLT_LanternCore")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_nanite", False)

    vc = expr(mat, u.MaterialExpressionVertexColor, -1180, -100)
    fres = expr(mat, u.MaterialExpressionFresnel, -1180, 140, exponent=1.2, base_reflect_fraction=0.0)
    n_omf = expr(mat, u.MaterialExpressionOneMinus, -960, 140)
    wire(fres, "", n_omf, "")
    n_soft = MEL.create_material_expression(mat, u.MaterialExpressionPower, -780, 140)
    wire(n_omf, "", n_soft, "Base")
    wire(const_f(mat, 1.45, -960, 240), "", n_soft, "Exp")

    # Opacity: soft core heart fading gently toward flame tip (VC.G) and grazing edges
    n_tip = binop(mat, u.MaterialExpressionSubtract, const_f(mat, 1.0, -960, -240), binop(mat, u.MaterialExpressionMultiply, vc, const_f(mat, 0.35, -1040, -180), -900, -180, a_pin="G"), -720, -200)
    n_op_r = lerp_node(mat, const_f(mat, 0.28, -960, 0), const_f(mat, 0.92, -960, 60), vc, -720, 20, alpha_pin="R")
    n_op_1 = binop(mat, u.MaterialExpressionMultiply, n_soft, n_op_r, -520, 80)
    n_op_2 = binop(mat, u.MaterialExpressionMultiply, n_op_1, n_tip, -320, 40)
    p_en = expr(mat, u.MaterialExpressionScalarParameter, -520, 240, parameter_name="GlowEnabled", default_value=1.0)
    n_op_en = binop(mat, u.MaterialExpressionMultiply, n_op_2, p_en, -120, 100)
    wire_prop(n_op_en, "", u.MaterialProperty.MP_OPACITY)

    # Emissive color: rich ghostly cyan heart (VC.R=1) -> deep ethereal turquoise aura (VC.R=0.45)
    c_outer = expr(mat, u.MaterialExpressionVectorParameter, -960, 400, parameter_name="OuterColor", default_value=u.LinearColor(0.02, 0.72, 0.70, 1.0))
    c_inner = expr(mat, u.MaterialExpressionVectorParameter, -960, 560, parameter_name="CoreColor", default_value=u.LinearColor(0.26, 1.00, 0.94, 1.0))
    n_col = lerp_node(mat, c_outer, c_inner, vc, -660, 460, a_pin="RGB", b_pin="RGB", alpha_pin="R")

    n_pulse = make_eerie_pulse(mat, -1240, 760)
    p_int = expr(mat, u.MaterialExpressionScalarParameter, -520, 620, parameter_name="CoreIntensity", default_value=5.8)
    n_em1 = binop(mat, u.MaterialExpressionMultiply, n_pulse, p_int, -300, 640)
    n_em2 = binop(mat, u.MaterialExpressionMultiply, n_em1, p_en, -140, 600)
    n_em = binop(mat, u.MaterialExpressionMultiply, n_col, n_em2, 40, 520)
    wire_prop(n_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    # Gentle GPU WPO spectral sway near upper flame tip (VC.G^1.5, +/-0.55 cm XY, +/-0.35 cm Z)
    n_time = expr(mat, u.MaterialExpressionTime, -1180, 1140)
    n_wpo_mask = MEL.create_material_expression(mat, u.MaterialExpressionPower, -940, 1060)
    wire(vc, "G", n_wpo_mask, "Base")
    wire(const_f(mat, 1.5, -1120, 1040), "", n_wpo_mask, "Exp")

    sx = expr(mat, u.MaterialExpressionSine, -780, 1140)
    wire(binop(mat, u.MaterialExpressionMultiply, n_time, const_f(mat, 0.42, -1000, 1140), -900, 1140), "", sx, "")
    sy = expr(mat, u.MaterialExpressionSine, -780, 1240)
    wire(binop(mat, u.MaterialExpressionAdd, binop(mat, u.MaterialExpressionMultiply, n_time, const_f(mat, 0.59, -1060, 1240), -960, 1240), const_f(mat, 0.31, -960, 1300), -860, 1240), "", sy, "")
    sz = expr(mat, u.MaterialExpressionSine, -780, 1340)
    wire(binop(mat, u.MaterialExpressionMultiply, n_time, const_f(mat, 0.77, -1000, 1340), -900, 1340), "", sz, "")

    dx = binop(mat, u.MaterialExpressionMultiply, sx, const_f(mat, 0.55, -620, 1140), -520, 1140)
    dy = binop(mat, u.MaterialExpressionMultiply, sy, const_f(mat, 0.55, -620, 1240), -520, 1240)
    dz = binop(mat, u.MaterialExpressionMultiply, sz, const_f(mat, 0.35, -620, 1340), -520, 1340)
    n_xy = expr(mat, u.MaterialExpressionAppendVector, -360, 1180)
    wire(dx, "", n_xy, "A")
    wire(dy, "", n_xy, "B")
    n_xyz = expr(mat, u.MaterialExpressionAppendVector, -200, 1240)
    wire(n_xy, "", n_xyz, "A")
    wire(dz, "", n_xyz, "B")
    n_wpo = binop(mat, u.MaterialExpressionMultiply, n_xyz, n_wpo_mask, -20, 1200)
    wire_prop(n_wpo, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    MEL.recompile_material(mat)
    save_asset_strict(mat, pkg)
    print(f"[MAT] {pkg} translucent unlit nanite=False exprs={MEL.get_num_material_expressions(mat)}", flush=True)
    return mat


def import_static_mesh(fbx_path: str, dst_name: str, mat_obj, enable_nanite: bool, collision_boxes: list[dict] | None):
    pkg = f"{DST_MESH}/{dst_name}"
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

    smd = opts.static_mesh_import_data
    smd.combine_meshes = True
    smd.auto_generate_collision = False
    smd.remove_degenerates = False
    smd.build_nanite = enable_nanite
    smd.generate_lightmap_u_vs = enable_nanite
    smd.convert_scene = True
    smd.convert_scene_unit = False
    smd.import_uniform_scale = 1.0
    smd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    smd.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE
    smd.vertex_color_import_option = u.VertexColorImportOption.REPLACE

    task = u.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = DST_MESH
    task.destination_name = dst_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    ATS.import_asset_tasks([task])

    sm = u.load_asset(pkg) or EAL.load_asset(pkg)
    if not sm:
        raise RuntimeError(f"StaticMesh import failed: {pkg}")
    sm.modify()

    sms = sm.get_editor_property("static_materials")
    for i in range(len(sms)):
        sm.set_material(i, mat_obj)

    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", enable_nanite)
    if enable_nanite:
        try:
            ns.set_editor_property("explicit_tangents", True)
        except Exception:
            pass
        ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.RELATIVE_ERROR)
        ns.set_editor_property("fallback_relative_error", 0.25)
    SM_SUB.set_nanite_settings(sm, ns, apply_changes=True)

    SM_SUB.remove_collisions(sm)
    if collision_boxes:
        body = sm.get_editor_property("body_setup")
        if body is None:
            SM_SUB.add_simple_collisions(sm, u.ScriptingCollisionShapeType.BOX)
            body = sm.get_editor_property("body_setup")
        body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        agg = body.get_editor_property("agg_geom")
        boxes = []
        for cb in collision_boxes:
            cx, cy, cz = cb["center"]
            sx, sy, sz = cb["extents"]
            b = u.KBoxElem()
            b.set_editor_property("center", u.Vector(float(cx), float(cy), float(cz)))
            b.set_editor_property("x", float(sx))
            b.set_editor_property("y", float(sy))
            b.set_editor_property("z", float(sz))
            boxes.append(b)
        agg.set_editor_property("box_elems", boxes)
        body.set_editor_property("agg_geom", agg)
        sm.set_editor_property("body_setup", body)

    save_asset_strict(sm, pkg)

    bounds = sm.get_bounds()
    sz = [round(float(bounds.box_extent.x * 2.0), 2), round(float(bounds.box_extent.y * 2.0), 2), round(float(bounds.box_extent.z * 2.0), 2)]
    tris = int(sm.get_num_triangles(0))
    ns_chk = bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled"))
    assert ns_chk == enable_nanite, f"{dst_name} nanite mismatch: {ns_chk} != {enable_nanite}"
    box_cnt = len(sm.get_editor_property("body_setup").get_editor_property("agg_geom").get_editor_property("box_elems")) if sm.get_editor_property("body_setup") else 0
    if collision_boxes:
        assert box_cnt == len(collision_boxes), f"{dst_name} boxes={box_cnt} != {len(collision_boxes)}"
    print(f"[MESH] {pkg} nanite={ns_chk} tris={tris} boxes={box_cnt} size_cm={sz}", flush=True)
    return {"asset": pkg, "nanite": ns_chk, "tris": tris, "boxes": box_cnt, "size_cm": sz}


def main():
    t0 = time.time()
    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    tex_bc = u.load_asset(f"{DST_TEX}/T_HM_WLT_Trough_BC")
    tex_n = u.load_asset(f"{DST_TEX}/T_HM_WLT_Trough_N")
    tex_orm = u.load_asset(f"{DST_TEX}/T_HM_WLT_Trough_ORM")
    assert tex_bc and tex_n and tex_orm, "Existing streaming textures missing!"

    mat_trough = build_trough_material_v2(tex_bc, tex_n, tex_orm)
    mat_glass = build_translucent_lantern_glass_material()
    mat_core = build_cyan_spirit_core_material()

    m_trough = import_static_mesh(man["fbx"], "SM_HM_WLT_Trough", mat_trough, True, man["collision_boxes_ue_cm"])
    m_glass = import_static_mesh(man["fbx_glass"], "SM_HM_WLT_LanternGlass", mat_glass, False, None)
    m_core = import_static_mesh(man["fbx_core"], "SM_HM_WLT_LanternCore", mat_core, False, None)

    try:
        u.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([DST_ROOT], True)
    except Exception:
        pass

    receipt = {
        "status": "PASS",
        "version": "V2_TranslucentCyanLantern",
        "elapsed_sec": round(time.time() - t0, 1),
        "destination_root": DST_ROOT,
        "materials": [
            f"{DST_MAT}/M_HM_WLT_Trough",
            f"{DST_MAT}/M_HM_WLT_LanternGlass",
            f"{DST_MAT}/M_HM_WLT_LanternCore",
        ],
        "meshes": {
            "trough": m_trough,
            "lantern_glass": m_glass,
            "lantern_core": m_core,
        },
        "lantern_center_ue_cm": man["lantern_center_ue_cm"],
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("WITHERED_LANTERN_TROUGH_V2_UE5_IMPORT_PASS", flush=True)


if __name__ == "__main__":
    main()
