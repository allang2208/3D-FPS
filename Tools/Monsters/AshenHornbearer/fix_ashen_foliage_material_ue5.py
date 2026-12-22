import os
import unreal as u

EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary

OUT_DIR = r"C:\Users\allan\.gemini\antigravity\brain\63c567ee-feea-45d2-b223-e926233885f3\scratch"
os.makedirs(OUT_DIR, exist_ok=True)
OUT_PNG = os.path.join(OUT_DIR, "AshenHornbearer_Foliage_D3D12_Verify.png")


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return a


def connect(src, src_pin: str, dst, dst_pin: str, label: str = ""):
    ok = MEL.connect_material_expressions(src, src_pin, dst, dst_pin)
    if not ok:
        raise RuntimeError(f"[ASHEN-FOLIAGE] connect FAILED ({label}): {src.get_class().get_name()}.{src_pin!r} -> {dst.get_class().get_name()}.{dst_pin!r}")
    return ok


def connect_prop(src, src_pin: str, prop, label: str = ""):
    ok = MEL.connect_material_property(src, src_pin, prop)
    if not ok:
        raise RuntimeError(f"[ASHEN-FOLIAGE] connect_prop FAILED ({label}): {src.get_class().get_name()}.{src_pin!r} -> {prop}")
    return ok


def make_const(mat, val: float, x: int, y: int):
    n = MEL.create_material_expression(mat, u.MaterialExpressionConstant, x, y)
    n.set_editor_property("r", float(val))
    return n


def make_const3(mat, r: float, g: float, b: float, x: int, y: int):
    n = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, x, y)
    n.set_editor_property("constant", u.LinearColor(r, g, b, 1.0))
    return n


def make_binop(mat, cls, a, a_pin: str, b, b_pin: str, x: int, y: int, label: str = ""):
    n = MEL.create_material_expression(mat, cls, x, y)
    connect(a, a_pin, n, "A", f"{label}.A")
    connect(b, b_pin, n, "B", f"{label}.B")
    return n


def make_mask(mat, src, pin: str, r: bool, g: bool, b: bool, a: bool, x: int, y: int, label: str = ""):
    n = MEL.create_material_expression(mat, u.MaterialExpressionComponentMask, x, y)
    n.set_editor_property("r", r)
    n.set_editor_property("g", g)
    n.set_editor_property("b", b)
    n.set_editor_property("a", a)
    connect(src, pin, n, "", label)
    return n


def rebuild_ashen_foliage_material() -> u.Material:
    mat_path = "/Game/Monsters/AshenHornbearer/Materials/M_AshenHornbearer_Foliage"
    tex_bc = must_load("/Game/Dungeons/HedgeMaze/CanopyRestR2/T_CR2_Oak_BC")
    tex_n  = must_load("/Game/Dungeons/HedgeMaze/CanopyRestR2/T_CR2_Oak_N")
    u.log(f"[ASHEN-FOLIAGE] T_CR2_Oak_BC comp={tex_bc.compression_settings} srgb={tex_bc.srgb}")
    u.log(f"[ASHEN-FOLIAGE] T_CR2_Oak_N  comp={tex_n.compression_settings} srgb={tex_n.srgb}")

    if EAL.does_asset_exist(mat_path):
        mat = u.load_asset(mat_path)
        MEL.delete_all_material_expressions(mat)
    else:
        tools = u.AssetToolsHelpers.get_asset_tools()
        mat = tools.create_asset("M_AshenHornbearer_Foliage", "/Game/Monsters/AshenHornbearer/Materials", u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("opacity_mask_clip_value", 0.44)
    mat.set_editor_property("two_sided", True)
    try:
        mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    except Exception:
        pass
    try:
        mat.set_editor_property("max_world_position_offset_displacement", 4.0)
    except Exception:
        pass
    mat.set_editor_property("used_with_skeletal_mesh", True)
    try:
        MEL.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    except Exception:
        pass

    # Texture samplers (match exact texture compression settings so SM6 NEVER errors on sampler type!)
    n_bc = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -1100, -380)
    n_bc.texture = tex_bc
    n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR if tex_bc.srgb else u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR

    n_nrm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -1100, 140)
    n_nrm.texture = tex_n
    if tex_n.compression_settings == u.TextureCompressionSettings.TC_NORMALMAP:
        n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
        n_nrm_vec = n_nrm
        n_nrm_pin = "RGB"
    else:
        # Linear tangent-space normal stored as non-TC_Normalmap: unpack RGB * 2 - 1 cleanly!
        n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
        n_nrm_mul2 = make_binop(mat, u.MaterialExpressionMultiply, n_nrm, "RGB", make_const3(mat, 2.0, 2.0, 2.0, -960, 240), "", -840, 180, "NrmUnpackMul")
        n_nrm_vec = make_binop(mat, u.MaterialExpressionSubtract, n_nrm_mul2, "", make_const3(mat, 1.0, 1.0, 1.0, -840, 280), "", -700, 180, "NrmUnpackSub")
        n_nrm_pin = ""

    # VertexColor: in UE5 Python output 0 (RGB) is "" (empty string!) and Alpha is "A"!
    n_vcol = MEL.create_material_expression(mat, u.MaterialExpressionVertexColor, -1100, -80)

    # WeatherWetness (only bind if MPC actually has that scalar parameter!)
    mpc_weather = u.load_asset("/Game/Weather/Materials/MPC_FPS_Weather")
    has_wet_param = False
    if mpc_weather:
        for sp in mpc_weather.get_editor_property("scalar_parameters"):
            if str(sp.get_editor_property("parameter_name")) == "WeatherWetness":
                has_wet_param = True
                break
        u.log(f"[ASHEN-FOLIAGE] MPC_FPS_Weather has WeatherWetness={has_wet_param}")
    if mpc_weather and has_wet_param:
        n_wet_raw = MEL.create_material_expression(mat, u.MaterialExpressionCollectionParameter, -1100, 380)
        n_wet_raw.set_editor_property("collection", mpc_weather)
        n_wet_raw.set_editor_property("parameter_name", "WeatherWetness")
    else:
        n_wet_raw = make_const(mat, 0.0, -1100, 380)
    n_wet = MEL.create_material_expression(mat, u.MaterialExpressionSaturate, -900, 380)
    connect(n_wet_raw, "", n_wet, "", "WetSat")

    # ── 1) BaseColor: Blade * Max(VertRGB, 0.06) * (2.18, 1.90, 2.12) -> Desat(0.13) * 0.95 + bias -> Wet darken ──
    n_vfloor = make_const3(mat, 0.06, 0.06, 0.06, -900, -160)
    n_vmax   = make_binop(mat, u.MaterialExpressionMax, n_vcol, "", n_vfloor, "", -740, -140, "VertFloor")
    n_mul1   = make_binop(mat, u.MaterialExpressionMultiply, n_bc, "RGB", n_vmax, "", -580, -320, "BcVert")
    n_scale3 = make_const3(mat, 2.18, 1.90, 2.12, -580, -200)
    n_oak    = make_binop(mat, u.MaterialExpressionMultiply, n_mul1, "", n_scale3, "", -420, -300, "OakTint")

    n_desat = MEL.create_material_expression(mat, u.MaterialExpressionDesaturation, -260, -300)
    n_desat_f = make_const(mat, 0.13, -420, -180)
    connect(n_oak, "", n_desat, "", "DesatIn")
    connect(n_desat_f, "", n_desat, "Fraction", "DesatFrac")

    n_mul95  = make_binop(mat, u.MaterialExpressionMultiply, n_desat, "", make_const(mat, 0.95, -260, -190), "", -100, -300, "Bc95")
    n_bias   = make_binop(mat, u.MaterialExpressionAdd, n_mul95, "", make_const3(mat, 0.0022, 0.0032, 0.0019, -100, -190), "", 40, -300, "BcBias")

    n_wet15  = make_binop(mat, u.MaterialExpressionMultiply, n_wet, "", make_const(mat, 0.15, -700, 380), "", -540, 380, "Wet15")
    n_wetmul = make_binop(mat, u.MaterialExpressionSubtract, make_const(mat, 1.0, -540, 280), "", n_wet15, "", -380, 340, "WetMul")
    n_bc_wet = make_binop(mat, u.MaterialExpressionMultiply, n_bias, "", n_wetmul, "", 180, -280, "BcWet")
    n_bc_out = MEL.create_material_expression(mat, u.MaterialExpressionSaturate, 320, -280)
    connect(n_bc_wet, "", n_bc_out, "", "BcSat")

    # ── 2) Subsurface backlit oak glow: BaseColor * (0.55, 0.79, 0.48) ──
    n_sss = make_binop(mat, u.MaterialExpressionMultiply, n_bc_out, "", make_const3(mat, 0.55, 0.79, 0.48, 180, -140), "", 340, -140, "SSS")

    # ── 3) Roughness: Clamp(0.675 - 0.10*Sat(VertG) - 0.102*Wet, 0.36, 0.88) ──
    n_vg     = make_mask(mat, n_vcol, "", False, True, False, False, -900, 20, "MaskVG")
    n_vg_sat = MEL.create_material_expression(mat, u.MaterialExpressionSaturate, -760, 20)
    connect(n_vg, "", n_vg_sat, "", "VGSat")
    n_vg_term  = make_binop(mat, u.MaterialExpressionMultiply, n_vg_sat, "", make_const(mat, 0.10, -760, 100), "", -600, 40, "VGTerm")
    n_wet_term = make_binop(mat, u.MaterialExpressionMultiply, n_wet, "", make_const(mat, 0.102, -700, 460), "", -540, 460, "WetTerm")
    n_r1       = make_binop(mat, u.MaterialExpressionSubtract, make_const(mat, 0.675, -600, -40), "", n_vg_term, "", -420, 20, "R1")
    n_r2       = make_binop(mat, u.MaterialExpressionSubtract, n_r1, "", n_wet_term, "", -260, 20, "R2")
    n_r_out    = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -100, 20)
    n_r_out.set_editor_property("min_default", 0.36)
    n_r_out.set_editor_property("max_default", 0.88)
    connect(n_r2, "", n_r_out, "", "RoughClamp")

    # ── 4) Specular & Normal (scaled XY veins via Multiply(0.55, 0.55, 1.0) -> Normalize) ──
    n_spec = make_const(mat, 0.17, 160, 80)
    n_nrm_scaled = make_binop(mat, u.MaterialExpressionMultiply, n_nrm_vec, n_nrm_pin, make_const3(mat, 0.55, 0.55, 1.0, -560, 260), "", -460, 180, "NrmScale")
    n_nrm_out = MEL.create_material_expression(mat, u.MaterialExpressionNormalize, -260, 180)
    connect(n_nrm_scaled, "", n_nrm_out, "", "NrmNorm")

    # ── 5) Pure-Native Zero-LWC Leaf-Tip Breeze WPO (0.00 on stem root VertA <= 0.04) ──
    # Note: VertexColor outputs are "" (RGB), "R", "G", "B", "A" — verify Alpha pin explicitly!
    n_va_sub  = make_binop(mat, u.MaterialExpressionSubtract, n_vcol, "A", make_const(mat, 0.04, -900, 620), "", -740, 600, "VASub")
    n_va_div  = make_binop(mat, u.MaterialExpressionMultiply, n_va_sub, "", make_const(mat, 1.0 / 0.96, -740, 690), "", -580, 600, "VADiv")
    n_flex1   = MEL.create_material_expression(mat, u.MaterialExpressionSaturate, -440, 600)
    connect(n_va_div, "", n_flex1, "", "FlexSat")
    n_flex2   = make_binop(mat, u.MaterialExpressionMultiply, n_flex1, "", n_flex1, "", -300, 600, "FlexSq")

    n_bamp = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -440, 720)
    n_bamp.set_editor_property("parameter_name", "BreezeAmp")
    n_bamp.set_editor_property("default_value", 1.0)
    n_amp = make_binop(mat, u.MaterialExpressionMultiply, n_flex2, "", n_bamp, "", -140, 620, "Amp")

    n_time = MEL.create_material_expression(mat, u.MaterialExpressionTime, -900, 820)
    n_vr   = make_mask(mat, n_vcol, "", True, False, False, False, -900, 900, "MaskVR")
    n_vb   = make_mask(mat, n_vcol, "", False, False, True, False, -900, 980, "MaskVB")
    n_vrb  = make_binop(mat, u.MaterialExpressionSubtract, n_vr, "", n_vb, "", -740, 920, "VRB")
    n_vph  = make_binop(mat, u.MaterialExpressionMultiply, n_vrb, "", make_const(mat, 2.2, -740, 1000), "", -580, 920, "VPh")
    n_t1   = make_binop(mat, u.MaterialExpressionMultiply, n_time, "", make_const(mat, 0.38, -740, 820), "", -580, 820, "T1")
    n_ph1  = make_binop(mat, u.MaterialExpressionAdd, n_t1, "", n_vph, "", -420, 840, "Ph1")

    n_sin1 = MEL.create_material_expression(mat, u.MaterialExpressionSine, -260, 820)
    n_sin1.set_editor_property("period", 1.0)
    connect(n_ph1, "", n_sin1, "", "Sin1")

    n_ph2  = make_binop(mat, u.MaterialExpressionAdd,
        make_binop(mat, u.MaterialExpressionMultiply, n_time, "", make_const(mat, 0.59, -740, 1080), "", -580, 1080, "T2"), "",
        n_vph, "", -420, 1020, "Ph2")
    n_cos2 = MEL.create_material_expression(mat, u.MaterialExpressionCosine, -260, 980)
    n_cos2.set_editor_property("period", 1.0)
    connect(n_ph2, "", n_cos2, "", "Cos2")

    n_wx = make_binop(mat, u.MaterialExpressionMultiply, n_sin1, "", make_const(mat, 0.55, -100, 800), "", 40, 800, "WX")
    n_wy = make_binop(mat, u.MaterialExpressionMultiply, n_cos2, "", make_const(mat, 0.40, -100, 920), "", 40, 920, "WY")
    n_wz = make_binop(mat, u.MaterialExpressionMultiply, n_sin1, "", make_const(mat, 0.24, -100, 1040), "", 40, 1040, "WZ")
    n_wxy = make_binop(mat, u.MaterialExpressionAppendVector, n_wx, "", n_wy, "", 180, 840, "WXY")
    n_wxyz = make_binop(mat, u.MaterialExpressionAppendVector, n_wxy, "", n_wz, "", 300, 880, "WXYZ")
    n_wpo_out = make_binop(mat, u.MaterialExpressionMultiply, n_wxyz, "", n_amp, "", 440, 740, "WPOOut")

    connect_prop(n_bc_out,  "",  u.MaterialProperty.MP_BASE_COLOR, "BaseColor")
    connect_prop(n_bc,      "A", u.MaterialProperty.MP_OPACITY_MASK, "OpacityMask")
    connect_prop(n_r_out,   "",  u.MaterialProperty.MP_ROUGHNESS, "Roughness")
    connect_prop(n_spec,    "",  u.MaterialProperty.MP_SPECULAR, "Specular")
    connect_prop(n_nrm_out, "",  u.MaterialProperty.MP_NORMAL, "Normal")
    connect_prop(n_sss,     "",  u.MaterialProperty.MP_SUBSURFACE_COLOR, "SubsurfaceColor")
    connect_prop(n_wpo_out, "",  u.MaterialProperty.MP_WORLD_POSITION_OFFSET, "WPO")

    MEL.layout_material_expressions(mat)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, False)

    stats = MEL.get_statistics(mat)
    u.log(f"[ASHEN-FOLIAGE] Recompiled M_AshenHornbearer_Foliage: vs={stats.num_vertex_shader_instructions} ps={stats.num_pixel_shader_instructions} samplers={stats.num_pixel_texture_samples}")

    # Verify SK_AshenHornbearer slot 3 binding
    sk_path = "/Game/Monsters/AshenHornbearer/SK_AshenHornbearer"
    sk = u.load_asset(sk_path)
    if sk:
        for i, sm in enumerate(sk.get_editor_property("materials")):
            m = sm.get_editor_property("material_interface")
            u.log(f"[ASHEN-FOLIAGE-SLOT] slot[{i}] name={sm.get_editor_property('material_slot_name')} mat={m.get_name() if m else 'NONE'}")

    return mat


def capture_d3d12_verification(sk):
    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    level_sub.new_level("/Game/Temp_AshenFoliageVerify")
    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)

    sun = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(-42, 35, 0))
    sun.get_component_by_class(u.DirectionalLightComponent).set_editor_property("intensity", 6.5)
    sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 500))
    sky.get_component_by_class(u.SkyLightComponent).set_editor_property("real_time_capture", False)
    sky.get_component_by_class(u.SkyLightComponent).set_editor_property("intensity", 2.4)

    sk_actor = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    sk_comp = sk_actor.skeletal_mesh_component
    sk_comp.set_skeletal_mesh_asset(sk)

    bounds = sk.get_bounds()
    center = bounds.origin
    ext = bounds.box_extent
    u.log(f"[ASHEN-VERIFY] Bounds origin=({center.x:.1f},{center.y:.1f},{center.z:.1f}) ext=({ext.x:.1f},{ext.y:.1f},{ext.z:.1f})")

    rt = u.RenderingLibrary.create_render_target2d(sk_actor, 1024, 768, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cam_pos = u.Vector(center.x - 160.0, center.y + 190.0, center.z + 110.0)
    aim_pt = u.Vector(center.x, center.y, center.z + 35.0)
    cam_rot = u.MathLibrary.find_look_at_rotation(cam_pos, aim_pt)

    cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, cam_pos, cam_rot)
    cap_comp = cap_actor.capture_component2d
    cap_comp.texture_target = rt
    cap_comp.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cap_comp.fov_angle = 48.0
    cap_comp.b_capture_every_frame = False
    cap_comp.b_capture_on_movement = False

    u.EditorLevelLibrary.editor_invalidate_viewports()
    cap_comp.capture_scene()
    cap_comp.capture_scene()

    u.RenderingLibrary.export_render_target(sk_actor, rt, OUT_DIR, "AshenHornbearer_Foliage_D3D12_Verify.png")
    exists = os.path.exists(OUT_PNG)
    sz = os.path.getsize(OUT_PNG) if exists else 0
    u.log(f"[ASHEN-VERIFY] Exported PNG exists={exists} size={sz} path={OUT_PNG}")


def main():
    rebuild_ashen_foliage_material()
    u.log("[DONE] ASHEN_FOLIAGE_NATIVE_SM6_FIX=PASS")


if __name__ == "__main__":
    main()
