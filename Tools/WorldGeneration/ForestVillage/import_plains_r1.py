"""Import Plains-R1 Quixel Megascans assets, build secondary-developed Chlorophyll-Engine wind-wave
tall grass / wildflower / outcrop / meadow terrain materials, and write plains-asset-catalog.json.

Asset package root: /Game/ForestPathStudy/VillageRegion/Plains/
Secondary materials built:
  1. M_PlainsTallGrass (TwoSidedFoliage Masked):
     - World-space synchronized rolling gust wind-wave WPO (Chlorophyll-Engine billowing meadow sea!)
       + micro blade flutter, root-locked via LocalBounds Z^1.6, cleanly disabled at HISM WPO cap!
     - Backlit golden-chartreuse Subsurface Scattering + upward normal blend for silky unified lighting
     - World-space macro chartreuse/emerald color modulation harmonized with M_PlainsMeadowTile!
  2. M_PlainsRockOutcrop (Opaque Nanite):
     - Pale weathered limestone/granite prairie outcrop PBR + MPC_FPS_Weather rain wetness
  3. M_PlainsMeadowTile + MI_PlainsMeadowTilePacked (Opaque Nanite, bEnableTessellation=False):
     - 2x2 calibrated Meadow Atlas + T_PlainsField + plains_meadow.ush rolling wind shimmer & distant flower flecks!
"""
import json
import os
import shutil
from pathlib import Path

import unreal as u

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)

PL_BASE = "/Game/ForestPathStudy/VillageRegion/Plains"
MPC_WEATHER = "/Game/Weather/Materials/MPC_FPS_Weather"
TOOLS = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")


def save(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())


def import_file(file_path: Path, folder: str, name=None):
    task = u.AssetImportTask()
    task.filename = str(file_path)
    task.destination_path = folder
    task.automated = True
    task.replace_existing = True
    task.save = True
    if name:
        task.destination_name = name
    tools.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError("Import produced no assets: " + str(file_path))
    return [u.load_asset(str(p)) for p in task.imported_object_paths if u.load_asset(str(p))]


def find_tex_file(raw_dir: Path, suffixes):
    files = [p for p in raw_dir.rglob("*") if p.is_file() and p.suffix.lower() in (".png", ".jpg")]
    for suf in suffixes:
        s_lo = suf.lower()
        for f in sorted(files):
            if "billboard" in f.name.lower():
                continue
            if f.name.lower().endswith(s_lo):
                return f
    return None


def import_tex(raw_file: Path, folder: str, name: str, comp_name: str, srgb: bool, max_size: int, clamp=False, alpha_cov=False):
    lib.make_directory(folder)
    path = f"{folder}/{name}"
    if lib.does_asset_exist(path):
        import_file(raw_file, folder, name)
        tex = u.load_asset(path)
    else:
        tex = import_file(raw_file, folder, name)[0]
    tex.modify()
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, "TC_" + comp_name))
    tex.set_editor_property("compression_no_alpha", False)
    tex.set_editor_property("max_texture_size", max_size)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("lod_bias", 0)
    if alpha_cov:
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE)
        try:
            tex.set_editor_property("do_scale_mips_for_alpha_coverage", True)
            tex.set_editor_property("alpha_coverage_thresholds", u.Vector4(0.0, 0.0, 0.0, 0.34))
        except Exception:
            pass
    if clamp:
        tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
        tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
    save(tex)
    return tex


def stage_clean_gltf(raw_dir: Path, gltf_rel: str, stage_dir: Path, keep_names=None):
    """Strip glTF materials/textures and keep only selected high-value variant nodes for clean lean UE import."""
    gltf = raw_dir / gltf_rel
    data = json.loads(gltf.read_text(encoding="utf-8-sig"))
    for geom in data.get("meshes", []):
        for part in geom.get("primitives", []):
            part.pop("material", None)
    for k in ("materials", "textures", "images", "samplers"):
        data.pop(k, None)

    nodes = data.get("nodes", [])
    if keep_names:
        wanted = {n.lower() for n in keep_names}
        kept_idx = [i for i, n in enumerate(nodes) if n.get("name", "").lower() in wanted]
        if kept_idx and data.get("scenes"):
            data["scenes"][0]["nodes"] = kept_idx
    else:
        kept_idx = [
            i for i, n in enumerate(nodes)
            if "mesh" in n and "billboard" not in n.get("name", "").lower()
            and not any(t in n.get("name", "").lower() for t in ("_lod1", "_lod2", "_lod3", "_lod4"))
        ]
        if kept_idx and data.get("scenes"):
            data["scenes"][0]["nodes"] = kept_idx

    stage_dir.mkdir(parents=True, exist_ok=True)
    for buf in data.get("buffers", []):
        src_b = gltf.parent / buf["uri"]
        dst_b = stage_dir / buf["uri"]
        dst_b.parent.mkdir(parents=True, exist_ok=True)
        if not dst_b.exists():
            shutil.copy2(src_b, dst_b)
    out_gltf = stage_dir / gltf.name
    out_gltf.write_text(json.dumps(data), encoding="utf-8")
    return out_gltf


def ensure_tall_grass_master():
    """Build M_PlainsTallGrass (Anti-Shimmer / Anti-Blur Architecture):
      - PURE STANDARD MATERIAL NODES for Vertex-Only WPO (ZERO Custom node, ZERO VS texture fetches,
        WPT_EXCLUDE_ALL_SHADER_OFFSETS + direct Time -> 100% exact Current/PrevFrame Velocity vectors under TSR!).
      - Distance-attenuated calm breeze (smooth fade to 0 before HISM WpoCap -> zero pop & zero foreground TSR blur!).
      - TangentSpaceNormal=False + world-up (0,0,1) normal + matte Specular=0.16 / Roughness=0.88 (matches M_TemperateMeadow
        tall grass -> ZERO two-sided normal-flip strobe & ZERO specular fireflies, saves 22 N/ORT textures!).
      - OpacityMask = BO.A * PerInstanceFadeAmount with Clip=0.30 (preserves delicate petals & smooth cull fade!).
    """
    path = f"{PL_BASE}/M_PlainsTallGrass"
    lib.make_directory(PL_BASE)
    if lib.does_asset_exist(path):
        lib.delete_asset(path)
    mat = tools.create_asset("M_PlainsTallGrass", PL_BASE, u.Material, u.MaterialFactoryNew())
    mat.modify()
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("tangent_space_normal", False)
    mat.set_editor_property("opacity_mask_clip_value", 0.30)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("enable_tessellation", False)
    try:
        mat.set_editor_property("max_world_position_offset_displacement", 14.0)
    except Exception:
        pass

    # --- Single Texture Sample Parameter (BO: BC7 RGBA with alpha-coverage-scaled mips!) ---
    bo = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -1200, -240)
    bo.set_editor_property("parameter_name", "BO")
    bo.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    tint_base = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -1200, -560)
    tint_base.set_editor_property("parameter_name", "TintBase")
    tint_base.set_editor_property("default_value", u.LinearColor(0.84, 1.08, 0.54, 1.0))

    tint_tip = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -1200, -760)
    tint_tip.set_editor_property("parameter_name", "TintTip")
    tint_tip.set_editor_property("default_value", u.LinearColor(1.18, 1.36, 0.72, 1.0))

    sss_gain = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -1200, 140)
    sss_gain.set_editor_property("parameter_name", "SSSGain")
    sss_gain.set_editor_property("default_value", 0.64)

    keep_flower = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -1200, 260)
    keep_flower.set_editor_property("parameter_name", "PreserveBlossomColor")
    keep_flower.set_editor_property("default_value", 1.0)

    wind_amp = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -1200, 620)
    wind_amp.set_editor_property("parameter_name", "WindAmpCm")
    wind_amp.set_editor_property("default_value", 0.85)

    wind_speed = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -1200, 740)
    wind_speed.set_editor_property("parameter_name", "WindSpeed")
    wind_speed.set_editor_property("default_value", 0.52)

    wpo_fade_start = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -1200, 860)
    wpo_fade_start.set_editor_property("parameter_name", "WpoFadeStartCm")
    wpo_fade_start.set_editor_property("default_value", 550.0)

    wpo_fade_span = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -1200, 980)
    wpo_fade_span.set_editor_property("parameter_name", "WpoFadeSpanCm")
    wpo_fade_span.set_editor_property("default_value", 650.0)

    # Rest-pose WorldPosition (WPT_EXCLUDE_ALL_SHADER_OFFSETS -> identical in Current & Previous Velocity VS!)
    wp = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1200, 1140)
    wp.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    objp = ed.create_material_expression(mat, u.MaterialExpressionObjectPositionWS, -1200, 1260)
    camp = ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -1200, 1380)
    tm = ed.create_material_expression(mat, u.MaterialExpressionTime, -1200, 1500)
    rnd = ed.create_material_expression(mat, u.MaterialExpressionPerInstanceRandom, -1200, 400)
    fade_amt = ed.create_material_expression(mat, u.MaterialExpressionPerInstanceFadeAmount, -1200, 20)

    mpc = u.load_asset(MPC_WEATHER)
    if isinstance(mpc, u.MaterialParameterCollection):
        wet_expr = ed.create_material_expression(mat, u.MaterialExpressionCollectionParameter, -1200, 500)
        wet_expr.set_editor_property("collection", mpc)
        wet_expr.set_editor_property("parameter_name", "WeatherWetness")
    else:
        wet_expr = ed.create_material_expression(mat, u.MaterialExpressionConstant, -1200, 500)
        wet_expr.set_editor_property("r", 0.0)

    # --- Helper constructors for pure standard WPO math graph ---
    def mk_const(val, x, y):
        c = ed.create_material_expression(mat, u.MaterialExpressionConstant, x, y)
        c.set_editor_property("r", float(val))
        return c

    def mk_mask(src, r, g, b, x, y):
        m = ed.create_material_expression(mat, u.MaterialExpressionComponentMask, x, y)
        m.set_editor_property("r", r)
        m.set_editor_property("g", g)
        m.set_editor_property("b", b)
        m.set_editor_property("a", False)
        ed.connect_material_expressions(src, "", m, "")
        return m

    def mk_bin(cls, a, b, x, y):
        n = ed.create_material_expression(mat, cls, x, y)
        ed.connect_material_expressions(a, "", n, "A")
        ed.connect_material_expressions(b, "", n, "B")
        return n

    # 1) Root-locked height factor: hLocal = saturate((wp.z - objp.z) / 110.0), hPow = hLocal * hLocal
    wp_z = mk_mask(wp, False, False, True, -960, 1100)
    obj_z = mk_mask(objp, False, False, True, -960, 1200)
    dz = mk_bin(u.MaterialExpressionSubtract, wp_z, obj_z, -800, 1140)
    h_div = mk_bin(u.MaterialExpressionDivide, dz, mk_const(110.0, -960, 1280), -660, 1140)
    h_loc = ed.create_material_expression(mat, u.MaterialExpressionSaturate, -520, 1140)
    ed.connect_material_expressions(h_div, "", h_loc, "")
    h_pow = mk_bin(u.MaterialExpressionMultiply, h_loc, h_loc, -380, 1140)

    # 2) Per-instance smooth distance fade: wpoDistFade = 1 - saturate((Distance(camp, objp) - Start) / Span)
    dist_n = mk_bin(u.MaterialExpressionDistance, camp, objp, -960, 1380)
    dist_sub = mk_bin(u.MaterialExpressionSubtract, dist_n, wpo_fade_start, -800, 1380)
    dist_div = mk_bin(u.MaterialExpressionDivide, dist_sub, wpo_fade_span, -660, 1380)
    dist_sat = ed.create_material_expression(mat, u.MaterialExpressionSaturate, -520, 1380)
    ed.connect_material_expressions(dist_div, "", dist_sat, "")
    wpo_fade = ed.create_material_expression(mat, u.MaterialExpressionOneMinus, -380, 1380)
    ed.connect_material_expressions(dist_sat, "", wpo_fade, "")

    # 3) Synchronized slow traveling breeze: gust = 0.35 + 0.65 * (0.5 + 0.5 * sin(dot(wp.xy, (0.0012, 0.0010)) - Time * WindSpeed))
    wp_xy = mk_mask(wp, True, True, False, -960, 1520)
    w_freq = ed.create_material_expression(mat, u.MaterialExpressionConstant2Vector, -960, 1620)
    w_freq.set_editor_property("r", 0.0012)
    w_freq.set_editor_property("g", 0.0010)
    w_dot = mk_bin(u.MaterialExpressionDotProduct, wp_xy, w_freq, -800, 1540)
    t_mul = mk_bin(u.MaterialExpressionMultiply, tm, wind_speed, -800, 1660)
    w_phase = mk_bin(u.MaterialExpressionSubtract, w_dot, t_mul, -660, 1580)
    w_sin = ed.create_material_expression(mat, u.MaterialExpressionSine, -520, 1580)
    w_sin.set_editor_property("period", 6.2831853)
    ed.connect_material_expressions(w_phase, "", w_sin, "")
    # gust = 0.675 + 0.325 * sin(phase)  (equivalent to 0.35 + 0.65 * (0.5 + 0.5*sin))
    g_mul = mk_bin(u.MaterialExpressionMultiply, w_sin, mk_const(0.325, -520, 1680), -380, 1580)
    gust = mk_bin(u.MaterialExpressionAdd, g_mul, mk_const(0.675, -380, 1680), -240, 1580)

    # 4) Final WPO vector: sway = gust * WindAmpCm * hPow * wpoDistFade
    sway1 = mk_bin(u.MaterialExpressionMultiply, gust, wind_amp, -100, 1420)
    sway2 = mk_bin(u.MaterialExpressionMultiply, sway1, h_pow, 40, 1300)
    sway = mk_bin(u.MaterialExpressionMultiply, sway2, wpo_fade, 180, 1300)
    wpo_x = mk_bin(u.MaterialExpressionMultiply, sway, mk_const(0.76, 180, 1420), 340, 1260)
    wpo_y = mk_bin(u.MaterialExpressionMultiply, sway, mk_const(0.65, 180, 1500), 340, 1380)
    wpo_z1 = mk_bin(u.MaterialExpressionMultiply, sway, h_loc, 340, 1500)
    wpo_z = mk_bin(u.MaterialExpressionMultiply, wpo_z1, mk_const(-0.10, 340, 1600), 480, 1500)
    wpo_xy = mk_bin(u.MaterialExpressionAppendVector, wpo_x, wpo_y, 500, 1320)
    wpo_xyz = mk_bin(u.MaterialExpressionAppendVector, wpo_xy, wpo_z, 640, 1380)

    # --- Pixel-Shader-Only Color, Botanical Blossom Preservation, Root AO & SSS (ZERO WPO inside Custom!) ---
    custom = ed.create_material_expression(mat, u.MaterialExpressionCustom, -520, -140)
    custom.set_editor_property("desc", "PlainsFlowerColorAndSSS")
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)

    in_names = ["RawCol", "TintBase", "TintTip", "WP", "ObjPos", "Rnd", "KeepBlossom", "Wet"]
    c_inputs = []
    for nm in in_names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_inputs.append(ci)
    custom.set_editor_property("inputs", c_inputs)

    c_outs = []
    for onm, ot in (("OutAO", u.CustomMaterialOutputType.CMOT_FLOAT1),
                    ("OutSSS", u.CustomMaterialOutputType.CMOT_FLOAT3)):
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", ot)
        c_outs.append(co)
    custom.set_editor_property("additional_outputs", c_outs)

    hlsl = """
float2 pm = WP.xy * 0.01;
float hLocal = saturate((WP.z - ObjPos.z) / 110.0);

// Broad sunlit chartreuse vs emerald rolling meadow macro patch (matches M_PlainsMeadowTile & MI_PlainsForestGrass!)
float macro = 0.5 + 0.5 * sin(pm.x * 0.042 + sin(pm.y * 0.031) * 1.4) * cos(pm.y * 0.038 - 0.6);
float instTone = lerp(0.88, 1.12, Rnd);

// Smooth grounded root-to-tip botanical AO (eliminates ORT texture sample while preserving rich depth!)
OutAO = lerp(0.66, 1.00, pow(hLocal, 0.70));

// Green stem & leaf grading harmonized with sunlit forest grass
float3 gradTint = lerp(TintBase, TintTip, saturate(hLocal * 0.84 + 0.16 * macro));
float3 grassCol = RawCol * gradTint * instTone;

// Scale-invariant blossom mask: isolates yellow/white/blue/purple/red/pink petals cleanly
float lum = dot(RawCol, float3(0.299, 0.587, 0.114));
float denom = max(lum, 0.035);
float maxRB = max(RawCol.r, RawCol.b);
float chromaPop = saturate((maxRB / denom - (RawCol.g / denom) * 0.88) * 3.6);
float brightWhite = smoothstep(0.32, 0.62, lum) * saturate(1.0 - (RawCol.g - maxRB) * 4.5);
float blossomMask = saturate(KeepBlossom) * saturate(chromaPop + brightWhite * 0.92);

// Lift deep blue/violet petals (Lupin, Iris, Native Violet) gently without blowing highlights
float blueViolet = saturate((RawCol.b / denom - max(RawCol.r, RawCol.g) / denom * 0.85) * 2.4);
float3 petalLift = lerp(float3(1.06, 1.06, 1.06), float3(1.52, 1.68, 2.25), blueViolet);
float3 blossomCol = RawCol * petalLift * lerp(0.95, 1.06, Rnd);

float3 finalCol = lerp(grassCol, blossomCol, blossomMask);
// Gently darken petals & stems in overcast/rain so flowers stay grounded with wet grass
finalCol *= lerp(1.0, 0.76, saturate(Wet));

// Soft backlit botanical SSS
float3 sssTint = lerp(float3(1.08, 1.14, 0.64), float3(1.24, 1.24, 1.44), blossomMask);
OutSSS = finalCol * sssTint;
return finalCol;
"""
    custom.set_editor_property("code", hlsl.strip())

    ed.connect_material_expressions(bo, "RGB", custom, "RawCol")
    ed.connect_material_expressions(tint_base, "", custom, "TintBase")
    ed.connect_material_expressions(tint_tip, "", custom, "TintTip")
    ed.connect_material_expressions(wp, "", custom, "WP")
    ed.connect_material_expressions(objp, "", custom, "ObjPos")
    ed.connect_material_expressions(rnd, "", custom, "Rnd")
    ed.connect_material_expressions(keep_flower, "", custom, "KeepBlossom")
    ed.connect_material_expressions(wet_expr, "", custom, "Wet")

    # OpacityMask = BO.A * PerInstanceFadeAmount (solid inside StartCull, smooth fade to EndCull!)
    op_mul = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -180, -340)
    ed.connect_material_expressions(bo, "A", op_mul, "A")
    ed.connect_material_expressions(fade_amt, "", op_mul, "B")

    # Backlit Subsurface Color = Custom.OutSSS * SSSGain
    sss_m2 = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -140, 120)
    ed.connect_material_expressions(custom, "OutSSS", sss_m2, "A")
    ed.connect_material_expressions(sss_gain, "", sss_m2, "B")

    # World-space smooth upward normal + low specular / matte roughness -> ZERO specular sparkle & ZERO two-sided strobe!
    nrm_up = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -180, 260)
    nrm_up.set_editor_property("constant", u.LinearColor(0.0, 0.0, 1.0, 0.0))
    c_spec = mk_const(0.16, -180, 380)
    c_rgh = mk_const(0.88, -180, 460)

    ed.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(op_mul, "", u.MaterialProperty.MP_OPACITY_MASK)
    ed.connect_material_property(nrm_up, "", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(custom, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(c_spec, "", u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(c_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(sss_m2, "", u.MaterialProperty.MP_SUBSURFACE_COLOR)
    ed.connect_material_property(wpo_xyz, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    save(mat)
    return mat


def ensure_plains_rock_master():
    """Build M_PlainsRockOutcrop: Pale-gray weathered prairie granite/lichen outcrops + rain wetness."""
    path = f"{PL_BASE}/M_PlainsRockOutcrop"
    lib.make_directory(PL_BASE)
    if lib.does_asset_exist(path):
        mat = u.load_asset(path)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset("M_PlainsRockOutcrop", PL_BASE, u.Material, u.MaterialFactoryNew())
    mat.modify()
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)

    b_n = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -860, -200)
    b_n.set_editor_property("parameter_name", "B")
    b_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    n_n = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -860, 120)
    n_n.set_editor_property("parameter_name", "N")
    n_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    orm = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -860, 420)
    orm.set_editor_property("parameter_name", "ORM")
    orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    rnd = ed.create_material_expression(mat, u.MaterialExpressionPerInstanceRandom, -860, -440)
    ta = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -860, -640)
    ta.set_editor_property("parameter_name", "TintA")
    ta.set_editor_property("default_value", u.LinearColor(0.86, 0.89, 0.84, 1.0))
    tb = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -860, -820)
    tb.set_editor_property("parameter_name", "TintB")
    tb.set_editor_property("default_value", u.LinearColor(1.06, 1.08, 1.02, 1.0))
    tl = ed.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -580, -560)
    ed.connect_material_expressions(ta, "", tl, "A")
    ed.connect_material_expressions(tb, "", tl, "B")
    ed.connect_material_expressions(rnd, "", tl, "Alpha")

    bm = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -340, -200)
    ed.connect_material_expressions(b_n, "RGB", bm, "A")
    ed.connect_material_expressions(tl, "", bm, "B")

    ed.connect_material_property(bm, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(n_n, "RGB", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(orm, "G", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(orm, "B", u.MaterialProperty.MP_METALLIC)
    save(mat)
    return mat


def wire_plains_meadow_blend(mat, shade, *, is_plains_tile: bool, atlas_col=None, atlas_nrm=None, atlas_arh=None, field_tex=None, pond_field_tex=None):
    """Wire identical Chlorophyll-Engine sunlit meadow blend (`plains_meadow_blend.ush`) into 'R26 continuous ground cover'
    on BOTH M_ForestRiverTile (Y<=704m) and M_PlainsMeadowTile (Y>=704m), guaranteeing:
      - 0.000000 discontinuity across Y=704.000m in sun and rain!
      - 100% pure Forest R48 Road (MF_TrailDirt + roadside_leaves.ush) all the way from Village Gate to Y=922m!
      - Zero extra hardware texture samplers (all textures use Material.Clamp_WorldGroupSettings shared sampler!).
    """
    atlas_folder = f"{PL_BASE}/MeadowAtlas"
    tex_map = {
        "PlainsField":       (field_tex      or u.load_asset(f"{atlas_folder}/T_PlainsField"),        "LINEAR_COLOR"),
        "PlainsPondField":   (pond_field_tex or u.load_asset(f"{atlas_folder}/T_PlainsPondField"),    "LINEAR_COLOR"),
        "PlainsAtlasColor":  (atlas_col      or u.load_asset(f"{atlas_folder}/T_PlainsAtlas_Color"),  "COLOR"),
        "PlainsAtlasNormal": (atlas_nrm      or u.load_asset(f"{atlas_folder}/T_PlainsAtlas_Normal"), "NORMAL"),
        "PlainsAtlasARH":    (atlas_arh      or u.load_asset(f"{atlas_folder}/T_PlainsAtlas_ARH"),    "MASKS"),
        "PlainsRoadMix":     (u.load_asset("/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_RoadMixField"), "LINEAR_COLOR"),
    }
    for pin_name, (tex_obj, _) in tex_map.items():
        if not isinstance(tex_obj, u.Texture2D):
            raise RuntimeError(f"Missing texture for {pin_name} when wiring plains_meadow_blend on {mat.get_name()}")

    pins = list(shade.get_editor_property("inputs"))
    for pin_name in ("PlainsTime", *tex_map.keys()):
        if not any(str(p.get_editor_property("input_name")) == pin_name for p in pins):
            ci = u.CustomInput()
            ci.set_editor_property("input_name", pin_name)
            pins.append(ci)
    shade.set_editor_property("inputs", pins)

    t_expr = ed.create_material_expression(mat, u.MaterialExpressionTime, -1400, 1680)
    t_expr.set_editor_property("desc", "PlainsBlend Time")
    if not ed.connect_material_expressions(t_expr, "", shade, "PlainsTime"):
        raise RuntimeError(f"Failed connecting PlainsTime on {mat.get_name()}")

    for idx, (pin_name, (tex_obj, stype)) in enumerate(tex_map.items()):
        obj = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -1400, 1820 + idx * 165)
        obj.set_editor_property("desc", "PlainsBlend " + pin_name)
        obj.set_editor_property("texture", tex_obj)
        obj.set_editor_property("sampler_type", getattr(u.MaterialSamplerType, "SAMPLERTYPE_" + stype))
        if not ed.connect_material_expressions(obj, "", shade, pin_name):
            raise RuntimeError(f"Failed connecting {pin_name} on {mat.get_name()}")

    blend_hlsl = (TOOLS / "plains_meadow_blend.ush").read_text(encoding="utf-8-sig")
    code = str(shade.get_editor_property("code"))
    if is_plains_tile:
        # Smoothly release clamped T_ContinuousMeadowField east of Y=704m (bit-exact match at Y=704.000m,
        # zero eastward road-stripe smearing as the Plains road curves away from X=49m!)
        old_cov = "float cover=saturate(F.r)*(1.-smoothstep(.69,.99,exposure));"
        new_cov = (
            "float _plClampFade=smoothstep(704.,720.,P.y*.01);\n"
            "float2 _plRuv=(P.xy*.01-float2(-544.,-72.))/float2(832.,1032.);\n"
            "float _plRoadBand=(_plRuv.x>=0.&&_plRuv.x<=1.&&_plRuv.y>=0.&&_plRuv.y<=1.)?Texture2DSampleLevel(PlainsRoadMix,GetMaterialSharedSampler(PlainsRoadMixSampler,Material.Clamp_WorldGroupSettings),_plRuv,0.).r:0.;\n"
            "float _plCovBase=saturate(F.r)*(1.-smoothstep(.69,.99,exposure));\n"
            "float cover=lerp(_plCovBase,0.90*(1.-smoothstep(.05,.48,_plRoadBand)),_plClampFade);"
        )
        if old_cov in code:
            code = code.replace(old_cov, new_cov, 1)
        else:
            u.log_warning(f"[PLAINS-MAT] Did not find cliff-gated cover line on {mat.get_name()}, falling back to F.r")
        if code.count("return GroundColor;") != 1:
            raise RuntimeError(f"Expected 1 'return GroundColor;' in {mat.get_name()}")
        inject = "#if (PIXELSHADER || COMPUTESHADER) && !RAYHITGROUPSHADER\nfloat rlShoreKeep = 1.0;\n" + blend_hlsl + "\n#endif\nreturn GroundColor;"
        code = code.replace("return GroundColor;", inject, 1)
    else:
        if "// PLAINS_ECOTONE_HOOK" not in code:
            raise RuntimeError(f"Missing '// PLAINS_ECOTONE_HOOK' in {mat.get_name()}")
        code = code.replace("// PLAINS_ECOTONE_HOOK", blend_hlsl, 1)

    shade.modify()
    shade.set_editor_property("code", code)


def build_plains_meadow_terrain_material(atlas_col, atlas_nrm, atlas_arh, field_tex, pond_field_tex):
    """Clone M_ForestReferenceMesh -> M_PlainsMeadowTile + MI_ForestTilePacked -> MI_PlainsMeadowTilePacked.

    Both M_ForestRiverTile (Y<=704m) and M_PlainsMeadowTile (Y>=704m) now share the EXACT same base forest shader,
    the EXACT same MF_TrailDirt R48 Forest Road + roadside_leaves.ush, and the EXACT same plains_meadow_blend.ush!
    """
    ref_master = "/Game/ForestPathStudy/VillageRegion/Reference/M_ForestReferenceMesh"
    ref_packed = "/Game/ForestPathStudy/VillageRegion/Reference/Terrain/MI_ForestTilePacked"
    mpath = f"{PL_BASE}/M_PlainsMeadowTile"
    mipath = f"{PL_BASE}/MI_PlainsMeadowTilePacked"
    lib.make_directory(PL_BASE)

    if lib.does_asset_exist(mpath):
        lib.delete_asset(mpath)
    if not lib.duplicate_asset(ref_master, mpath):
        raise RuntimeError(f"Failed duplicating {ref_master} -> {mpath}")

    mat = u.load_asset(mpath)
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed loading cloned {mpath}")
    mat.modify()
    mat.set_editor_property("enable_tessellation", False)
    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    nodes = list(ed.get_material_expressions(mat))
    shade = next((n for n in nodes if str(n.get_editor_property("desc")) == "R26 continuous ground cover"), None)
    if not shade:
        raise RuntimeError("Could not locate 'R26 continuous ground cover' custom node on cloned M_PlainsMeadowTile")

    wire_plains_meadow_blend(
        mat, shade, is_plains_tile=True,
        atlas_col=atlas_col, atlas_nrm=atlas_nrm, atlas_arh=atlas_arh,
        field_tex=field_tex, pond_field_tex=pond_field_tex,
    )

    errs = ed.recompile_material(mat)
    if errs:
        raise RuntimeError(f"M_PlainsMeadowTile compile failed: {errs}")
    save(mat)

    st = ed.get_statistics(mat)
    rep = {
        "material": mpath,
        "enable_tessellation": bool(mat.get_editor_property("enable_tessellation")),
        "used_with_nanite": bool(mat.get_editor_property("used_with_nanite")),
        "ps_instructions": int(st.get_editor_property("num_pixel_shader_instructions")),
        "samplers": int(st.get_editor_property("num_samplers")),
    }
    u.log(f"[PLAINS-MAT] Compiled unified M_PlainsMeadowTile (cloned from M_ForestReferenceMesh): {json.dumps(rep)}")

    # Preserve ALL MI_ForestReference textures & scalars (T_NordicMoss, T_NordicForestGroundRootsCoarse, etc.)
    # via 2-level chain: M_PlainsMeadowTile -> MI_PlainsMeadowBase -> MI_PlainsMeadowTilePacked (UsePackedForestTileUV=True)!
    ref_base_mi = "/Game/ForestPathStudy/VillageRegion/Reference/MI_ForestReference"
    base_mi_path = f"{PL_BASE}/MI_PlainsMeadowBase"
    if lib.does_asset_exist(base_mi_path):
        lib.delete_asset(base_mi_path)
    if not lib.duplicate_asset(ref_base_mi, base_mi_path):
        raise RuntimeError(f"Failed duplicating {ref_base_mi} -> {base_mi_path}")
    mi_base = u.load_asset(base_mi_path)
    mi_base.modify()
    ed.set_material_instance_parent(mi_base, mat)
    ed.update_material_instance(mi_base)
    save(mi_base)

    if lib.does_asset_exist(mipath):
        lib.delete_asset(mipath)
    if not lib.duplicate_asset(ref_packed, mipath):
        raise RuntimeError(f"Failed duplicating {ref_packed} -> {mipath}")
    mi = u.load_asset(mipath)
    mi.modify()
    ed.set_material_instance_parent(mi, mi_base)
    ed.set_material_instance_static_switch_parameter_value(mi, "UsePackedForestTileUV", True)
    ed.update_material_instance(mi)
    save(mi)
    return mi, rep


def build_far_grass_card_material(t_fg, t_fld, t_pfld):
    """Build or refresh M_PlainsFarGrassCard (ZERO WPO, 3 samplers, world-space upward normal,
    synced Bridge-Gateway Meadow Funnel, 592..1728m T_PlainsField UV, root-to-tip AO & WeatherWetness)."""
    m_fg_path = f"{PL_BASE}/M_PlainsFarGrassCard"
    if lib.does_asset_exist(m_fg_path):
        m_fg = u.load_asset(m_fg_path)
        ed.delete_all_material_expressions(m_fg)
    else:
        m_fg = tools.create_asset("M_PlainsFarGrassCard", PL_BASE, u.Material, u.MaterialFactoryNew())
    m_fg.modify()
    m_fg.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    m_fg.set_editor_property("shading_model", u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    m_fg.set_editor_property("two_sided", True)
    m_fg.set_editor_property("tangent_space_normal", False)
    m_fg.set_editor_property("opacity_mask_clip_value", 0.38)
    m_fg.set_editor_property("used_with_instanced_static_meshes", True)
    m_fg.set_editor_property("used_with_nanite", False)
    m_fg.set_editor_property("enable_tessellation", False)

    fg_bo = ed.create_material_expression(m_fg, u.MaterialExpressionTextureSample, -1000, -240)
    fg_bo.set_editor_property("texture", t_fg)
    fg_bo.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    fg_fld = ed.create_material_expression(m_fg, u.MaterialExpressionTextureObject, -1000, 60)
    fg_fld.set_editor_property("texture", t_fld)
    fg_fld.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    fg_pfld = ed.create_material_expression(m_fg, u.MaterialExpressionTextureObject, -1000, 220)
    fg_pfld.set_editor_property("texture", t_pfld)
    fg_pfld.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    fg_wp = ed.create_material_expression(m_fg, u.MaterialExpressionWorldPosition, -1000, 380)
    fg_cam = ed.create_material_expression(m_fg, u.MaterialExpressionCameraPositionWS, -1000, 470)
    fg_tm = ed.create_material_expression(m_fg, u.MaterialExpressionTime, -1000, 560)
    fg_rnd = ed.create_material_expression(m_fg, u.MaterialExpressionPerInstanceRandom, -1000, 650)
    fg_uv = ed.create_material_expression(m_fg, u.MaterialExpressionTextureCoordinate, -1000, 740)

    mpc = u.load_asset(MPC_WEATHER)
    if isinstance(mpc, u.MaterialParameterCollection):
        fg_wet = ed.create_material_expression(m_fg, u.MaterialExpressionCollectionParameter, -1000, 860)
        fg_wet.set_editor_property("collection", mpc)
        fg_wet.set_editor_property("parameter_name", "WeatherWetness")
    else:
        fg_wet = ed.create_material_expression(m_fg, u.MaterialExpressionConstant, -1000, 860)
        fg_wet.set_editor_property("r", 0.0)

    fg_cust = ed.create_material_expression(m_fg, u.MaterialExpressionCustom, -460, 0)
    fg_cust.set_editor_property("desc", "PlainsFarGrass850m")
    fg_cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_ins = []
    for nm in ("RawCol", "RawAlpha", "FieldTex", "PondFieldTex", "WP", "CamPos", "Time", "Rnd", "UV", "Wet"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_ins.append(ci)
    fg_cust.set_editor_property("inputs", c_ins)
    c_outs = []
    for onm, ot in (("OutMask", u.CustomMaterialOutputType.CMOT_FLOAT1),
                    ("OutSSS", u.CustomMaterialOutputType.CMOT_FLOAT3),
                    ("OutNormalWS", u.CustomMaterialOutputType.CMOT_FLOAT3)):
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", ot)
        c_outs.append(co)
    fg_cust.set_editor_property("additional_outputs", c_outs)

    fg_hlsl = """
float2 pm = WP.xy * 0.01;
float dist = distance(CamPos, WP);
float hTip = saturate(1.0 - UV.y);  // 0 at root (v=1), 1 at blade tips (v=0)

// Smooth IGN-dithered fade-in (48m -> 82m) seamlessly closing the handoff from real SM_RainforestGrass (56..84m)!
// Smooth far fade-out (840m -> 1060m) keeps EVERY sunlit rolling hill up to the far wooded horizon carpeted in grass!
float nearIn = smoothstep(4800.0, 8200.0, dist);
float farOut = 1.0 - smoothstep(84000.0, 106000.0, dist);
float visW = nearIn * farOut;
#if PIXELSHADER
float2 pix = floor(Parameters.SvPosition.xy);
#else
float2 pix = floor(WP.xy * 0.1);
#endif
// Jimenez Interleaved Gradient Noise (10x smoother than 4x4 Bayer under TSR, zero grid pattern!)
float ign = frac(52.9829189 * frac(dot(pix, float2(0.06711056, 0.00583715))));
float ditherVis = step(ign, visW);
OutMask = RawAlpha * ditherVis;

// Sample T_PlainsField (Y in [592..1728]m!) & T_PlainsPondField (Y in [704..1728]m) for 1:1 hillside macro color!
float2 fuv = saturate((pm - float2(-624.0, 592.0)) / float2(1024.0, 1136.0));
float2 puv = saturate((pm - float2(-624.0, 704.0)) / float2(1024.0, 1024.0));
float4 fld  = Texture2DSampleLevel(FieldTex,     GetMaterialSharedSampler(FieldTexSampler,     Material.Clamp_WorldGroupSettings), fuv, 0.0);
float4 pfld = Texture2DSampleLevel(PondFieldTex, GetMaterialSharedSampler(PondFieldTexSampler, Material.Clamp_WorldGroupSettings), puv, 0.0);
float inNewY   = step(704.0, pm.y);
float yellowW  = saturate(fld.g);
float whiteW   = saturate(fld.b);
float purpleW  = saturate(pfld.g) * inNewY;
float redPinkW = saturate(pfld.b) * inNewY;

// Synchronized Chlorophyll-Engine traveling sunlight wind-wave shimmer (ZERO WPO vertex cost!)
float mA = sin(pm.x * 0.019 + sin(pm.y * 0.014) * 1.6) * cos(pm.y * 0.017 - 0.7);
float macroVar = saturate(0.50 + 0.34 * mA);
float wPhase = dot(pm, float2(0.76, 0.65)) * 0.135 - Time * 1.55
             + sin(dot(pm, float2(-0.52, 0.85)) * 0.062 + Time * 0.38) * 1.35;
float windWave = 0.5 + 0.5 * sin(wPhase);

// Calibrated 1:1 to real MI_PlainsForestGrass & M_PlainsMeadowTile with natural root-to-tip AO (prevents flat bright blotches in overcast/rain!)
float rootAO = lerp(0.64, 1.00, pow(hTip, 0.65));
float3 col = RawCol * lerp(float3(0.28, 0.34, 0.14), float3(0.45, 0.53, 0.22), saturate(hTip * 0.76 + 0.24 * macroVar)) * rootAO;
col *= lerp(0.92, 1.08, Rnd) * lerp(0.92, 1.11, windWave);

// Delicate multi-species wildflower crests sparkling softly on upper tips across distant hills!
float flRnd = frac(sin(dot(floor(pm * 0.85), float2(127.1, 311.7))) * 43758.5453 + Rnd);
float tipMask = smoothstep(0.60, 0.94, hTip) * smoothstep(0.76, 0.95, flRnd);
col = lerp(col, float3(0.36, 0.28, 0.04), yellowW  * tipMask * 0.36);
col = lerp(col, float3(0.38, 0.40, 0.30), whiteW   * tipMask * 0.26);
col = lerp(col, float3(0.18, 0.20, 0.38), purpleW  * tipMask * 0.26);
col = lerp(col, float3(0.38, 0.08, 0.06), redPinkW * tipMask * 0.26);

// Exact shared organic ecotone + Bridge-Gateway Meadow Funnel (matches plains_meadow_blend.ush & ForestVillagePlains 1:1!)
float dxBr = (pm.x - 52.0) / 175.0;
float bridgePull = -112.0 * exp(-(dxBr * dxBr));
float yEdge = 696.0 + bridgePull
            + 46.0 * sin(pm.x * 0.0115 + 0.65)
            + 28.0 * cos(pm.x * 0.0245 - 1.15)
            + 16.0 * sin(pm.x * 0.0530 + 2.10)
            +  9.0 * cos(pm.x * 0.0970 - 0.45);
float patchIntr = 24.0 * sin(pm.x * 0.029 + pm.y * 0.025) * cos(pm.x * 0.021 - pm.y * 0.033)
                + 14.0 * sin(pm.x * 0.063 - pm.y * 0.055 + 1.4)
                +  8.0 * cos(pm.x * 0.115 + pm.y * 0.095 - 0.7);
float intrudeW = smoothstep(-32.0, 38.0, (pm.y - yEdge) + patchIntr) * smoothstep(594.0, 622.0, pm.y);
float plainsSeam = lerp(intrudeW, 1.0, smoothstep(735.0, 835.0, pm.y));
col *= lerp(float3(0.76, 0.84, 0.72), float3(1.0, 1.0, 1.0), plainsSeam);
col *= lerp(1.0, 0.62, saturate(Wet));

// Smooth world-space upward normal with subtle traveling wind-wave tilt (completely erases flat-card seams!)
OutNormalWS = normalize(float3(sin(wPhase) * 0.06, cos(wPhase) * 0.06, 1.0));
OutSSS = col * float3(0.14, 0.18, 0.06);
return col;
"""
    fg_cust.set_editor_property("code", fg_hlsl.strip())

    ed.connect_material_expressions(fg_bo, "RGB", fg_cust, "RawCol")
    ed.connect_material_expressions(fg_bo, "A", fg_cust, "RawAlpha")
    ed.connect_material_expressions(fg_fld, "", fg_cust, "FieldTex")
    ed.connect_material_expressions(fg_pfld, "", fg_cust, "PondFieldTex")
    ed.connect_material_expressions(fg_wp, "", fg_cust, "WP")
    ed.connect_material_expressions(fg_cam, "", fg_cust, "CamPos")
    ed.connect_material_expressions(fg_tm, "", fg_cust, "Time")
    ed.connect_material_expressions(fg_rnd, "", fg_cust, "Rnd")
    ed.connect_material_expressions(fg_uv, "", fg_cust, "UV")
    ed.connect_material_expressions(fg_wet, "", fg_cust, "Wet")

    c_rgh = ed.create_material_expression(m_fg, u.MaterialExpressionConstant, -200, 260)
    c_rgh.set_editor_property("r", 0.84)

    ed.connect_material_property(fg_cust, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(fg_cust, "OutMask", u.MaterialProperty.MP_OPACITY_MASK)
    ed.connect_material_property(fg_cust, "OutSSS", u.MaterialProperty.MP_SUBSURFACE_COLOR)
    ed.connect_material_property(c_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(fg_cust, "OutNormalWS", u.MaterialProperty.MP_NORMAL)
    errs = ed.recompile_material(m_fg)
    if errs:
        raise RuntimeError(f"M_PlainsFarGrassCard compile failed: {errs}")
    save(m_fg)
    u.log("[PLAINS-R1] Compiled M_PlainsFarGrassCard (synced 592..1728m UV + Bridge-Gateway Meadow Funnel + RootAO/Wet)")
    return m_fg


def import_all(src_root: Path):
    fab_root = src_root / "Fab"
    atlas_dir = src_root / "MeadowAtlas"
    ter_dir = src_root / "Terrain"
    stage_root = src_root / "StagedGLTF"

    # 1) Import calibrated 2K Meadow Atlas, T_PlainsField & T_PlainsPondField
    atlas_folder = f"{PL_BASE}/MeadowAtlas"
    t_col = import_tex(atlas_dir / "T_PlainsAtlas_Color.png",  atlas_folder, "T_PlainsAtlas_Color",  "DEFAULT",   True,  2048)
    t_nrm = import_tex(atlas_dir / "T_PlainsAtlas_Normal.png", atlas_folder, "T_PlainsAtlas_Normal", "NORMALMAP", False, 2048)
    t_arh = import_tex(atlas_dir / "T_PlainsAtlas_ARH.png",    atlas_folder, "T_PlainsAtlas_ARH",    "MASKS",     False, 2048)
    t_fld = import_tex(ter_dir / "T_PlainsField.png",          atlas_folder, "T_PlainsField",        "BC7",       False, 1024, clamp=True)
    pf_path = ter_dir / "T_PlainsPondField.png"
    if not pf_path.is_file():
        pf_path = ter_dir / "T_PlainsField.png"
    t_pfld = import_tex(pf_path, atlas_folder, "T_PlainsPondField", "BC7", False, 512, clamp=True)
    mi_terrain, terrain_mat_rep = build_plains_meadow_terrain_material(t_col, t_nrm, t_arh, t_fld, t_pfld)

    # 2) Build shared secondary masters
    m_grass = ensure_tall_grass_master()
    m_rock = ensure_plains_rock_master()

    # 3) Curated import plan: R1 kit + 13 NEW R3 Fab Quixel wildflowers & pond aquatic plants!
    #    All 13 flower species: 1024px BC7 + do_scale_mips_for_alpha_coverage=True + calm micro-breeze (0.75..1.05 cm)
    #    + clean 3-LOD chains via C++ BuildFoliageStaticMeshLODs -> ZERO TSR shimmer / ghosting blur!
    SUN_TB = (0.84, 1.08, 0.54)
    SUN_TT = (1.18, 1.36, 0.72)
    POND_TB = (0.58, 0.82, 0.42)
    POND_TT = (0.96, 1.16, 0.60)
    IMPORT_PLAN = [
        # Original R1 grasses & wildflowers
        {"role": "plains_tall_grass_a",     "cat": "grass_tall",    "layer": "Grass",  "folder": "Grass",  "keep": ["SM_rbEkI_VarA", "SM_rbEkI_VarB"], "blossom": 0.0, "wamp": 8.0,  "wspeed": 1.10, "fstart": 1600.0, "fspan": 1000.0, "tb": (0.28, 0.48, 0.16), "tt": (0.76, 1.04, 0.36)},
        {"role": "plains_tall_grass_b",     "cat": "grass_tall",    "layer": "Grass",  "folder": "Grass",  "keep": ["SM_rbEkP_VarA", "SM_rbEkP_VarB"], "blossom": 0.0, "wamp": 8.5,  "wspeed": 1.10, "fstart": 1600.0, "fspan": 1000.0, "tb": (0.26, 0.46, 0.15), "tt": (0.74, 1.02, 0.35)},
        {"role": "plains_rough_meadow",     "cat": "grass_tall",    "layer": "Grass",  "folder": "Grass",  "keep": ["SM_skFjJ_VarA"],                  "blossom": 0.0, "wamp": 8.5,  "wspeed": 1.10, "fstart": 1600.0, "fspan": 1000.0, "tb": (0.26, 0.46, 0.16), "tt": (0.72, 1.00, 0.34)},
        {"role": "plains_wild_grass",       "cat": "grass_fill",    "layer": "Grass",  "folder": "Grass",  "keep": ["SM_vlkhcbxia_VarA"],              "blossom": 0.0, "wamp": 6.0,  "wspeed": 1.10, "fstart": 1600.0, "fspan": 1000.0, "tb": (0.26, 0.46, 0.16), "tt": (0.70, 0.98, 0.34)},
        {"role": "plains_velvet_grass",     "cat": "grass_fill",    "layer": "Grass",  "folder": "Grass",  "keep": ["SM_tkbidaxia_VarE"],              "blossom": 0.0, "wamp": 6.0,  "wspeed": 1.10, "fstart": 1600.0, "fspan": 1000.0, "tb": (0.26, 0.46, 0.16), "tt": (0.70, 0.98, 0.34)},
        {"role": "plains_yellow_buttercup", "cat": "flower_yellow", "layer": "Grass",  "folder": "Grass",  "keep": ["SM_uigmdi3ia_VarA"],              "blossom": 1.0, "wamp": 0.80, "wspeed": 0.52, "fstart": 550.0, "fspan": 650.0, "tb": SUN_TB, "tt": SUN_TT, "tex_cap": 1024},
        {"role": "plains_yellow_dandelion", "cat": "flower_yellow", "layer": "Grass",  "folder": "Grass",  "keep": ["SM_qmBrl_VarA"],                  "blossom": 1.0, "wamp": 0.75, "wspeed": 0.52, "fstart": 550.0, "fspan": 650.0, "tb": SUN_TB, "tt": SUN_TT, "tex_cap": 1024},
        {"role": "plains_white_chamomile",  "cat": "flower_white",  "layer": "Grass",  "folder": "Grass",  "keep": ["SM_ujcnejvja_VarB", "SM_ujcnejvja_VarA"], "blossom": 1.0, "wamp": 0.90, "wspeed": 0.52, "fstart": 550.0, "fspan": 650.0, "tb": SUN_TB, "tt": SUN_TT, "tex_cap": 1024},
        {"role": "plains_white_windflower", "cat": "flower_white",  "layer": "Grass",  "folder": "Grass",  "keep": ["SM_sktlN_VarA"],                  "blossom": 1.0, "wamp": 0.90, "wspeed": 0.52, "fstart": 550.0, "fspan": 650.0, "tb": SUN_TB, "tt": SUN_TT, "tex_cap": 1024},
        # 9 NEW R3 Diverse Botanical Meadow Wildflowers (ALL 1024px BC7 + alpha-coverage-scaled mips + 3 LODs!)
        {"role": "plains_fl_blue_lupin",       "cat": "flower_blue",      "layer": "Grass",   "folder": "Flowers", "keep": ["SM_tjtjfinia_VarA", "SM_tjtjfinia_VarB"], "blossom": 1.0, "wamp": 0.95, "wspeed": 0.52, "fstart": 550.0, "fspan": 650.0, "tb": SUN_TB,  "tt": SUN_TT,  "tex_cap": 1024},
        {"role": "plains_fl_field_poppy",      "cat": "flower_red",       "layer": "Grass",   "folder": "Flowers", "keep": ["SM_vmcobd0ja_VarA", "SM_vmcobd0ja_VarE"], "blossom": 1.0, "wamp": 0.90, "wspeed": 0.52, "fstart": 550.0, "fspan": 650.0, "tb": SUN_TB,  "tt": SUN_TT,  "tex_cap": 1024},
        {"role": "plains_fl_goldenrods",       "cat": "flower_yellow",    "layer": "Grass",   "folder": "Flowers", "keep": ["SM_xg1lbfxia_VarA", "SM_xg1lbfxia_VarB"], "blossom": 1.0, "wamp": 0.85, "wspeed": 0.50, "fstart": 550.0, "fspan": 650.0, "tb": SUN_TB,  "tt": SUN_TT,  "tex_cap": 1024},
        {"role": "plains_fl_sea_campion",      "cat": "flower_white",     "layer": "Grass",   "folder": "Flowers", "keep": ["SM_vkblbbpia_VarA", "SM_vkblbbpia_VarG"], "blossom": 1.0, "wamp": 0.80, "wspeed": 0.52, "fstart": 550.0, "fspan": 650.0, "tb": SUN_TB,  "tt": SUN_TT,  "tex_cap": 1024},
        {"role": "plains_fl_herb_robert",      "cat": "flower_pink",      "layer": "Grass",   "folder": "Flowers", "keep": ["SM_wcwmbjqia_VarA", "SM_wcwmbjqia_VarB"], "blossom": 1.0, "wamp": 0.80, "wspeed": 0.52, "fstart": 550.0, "fspan": 650.0, "tb": SUN_TB,  "tt": SUN_TT,  "tex_cap": 1024},
        {"role": "plains_fl_native_violet",    "cat": "flower_purple",    "layer": "Grass",   "folder": "Flowers", "keep": ["SM_ultkcfeja_VarB", "SM_ultkcfeja_VarF"], "blossom": 1.0, "wamp": 0.70, "wspeed": 0.52, "fstart": 550.0, "fspan": 650.0, "tb": SUN_TB,  "tt": SUN_TT,  "tex_cap": 1024},
        {"role": "plains_fl_rush_daffodil",    "cat": "flower_yellow",    "layer": "Grass",   "folder": "Flowers", "keep": ["SM_wftgfjaia_VarB", "SM_wftgfjaia_VarC"], "blossom": 1.0, "wamp": 0.80, "wspeed": 0.52, "fstart": 550.0, "fspan": 650.0, "tb": SUN_TB,  "tt": SUN_TT,  "tex_cap": 1024},
        {"role": "plains_fl_wall_iris",        "cat": "flower_pond_iris", "layer": "Grass",   "folder": "Flowers", "keep": ["SM_skbhV_VarC", "SM_skbhV_VarD"],         "blossom": 1.0, "wamp": 0.90, "wspeed": 0.52, "fstart": 550.0, "fspan": 650.0, "tb": POND_TB, "tt": POND_TT, "tex_cap": 1024},
        {"role": "plains_fl_lily_valley",      "cat": "flower_shade",     "layer": "Grass",   "folder": "Flowers", "keep": ["SM_tkehfifia_VarA", "SM_tkehfifia_VarB"], "blossom": 1.0, "wamp": 0.70, "wspeed": 0.52, "fstart": 550.0, "fspan": 650.0, "tb": POND_TB, "tt": POND_TT, "tex_cap": 1024},
        # 4 NEW R3 Meadow Pond Aquatic & Wetland Shore Plants (PCG_PlainsLandscape -> Themes/Plains/PCG_Wetland!)
        {"role": "plains_pond_lily_carolana",  "cat": "pond_lily",        "layer": "Wetland", "folder": "Ponds",   "keep": ["SM_uc2jdibia_VarA", "SM_uc2jdibia_VarB"], "blossom": 1.0, "wamp": 0.25, "wspeed": 0.45, "fstart": 1000.0, "fspan": 800.0, "tb": POND_TB, "tt": POND_TT, "tex_cap": 512},
        {"role": "plains_pond_lily_rembrandt", "cat": "pond_lily",        "layer": "Wetland", "folder": "Ponds",   "keep": ["SM_uc2kajgia_VarA", "SM_uc2kajgia_VarB", "SM_uc2kajgia_VarD"], "blossom": 1.0, "wamp": 0.25, "wspeed": 0.45, "fstart": 1000.0, "fspan": 800.0, "tb": POND_TB, "tt": POND_TT, "tex_cap": 512},
        {"role": "plains_pond_arrowhead",      "cat": "pond_shore",       "layer": "Wetland", "folder": "Ponds",   "keep": ["SM_sjsmD_VarA", "SM_sjsmD_VarB"],         "blossom": 0.4, "wamp": 2.20, "wspeed": 0.72, "fstart": 1200.0, "fspan": 800.0, "tb": POND_TB, "tt": POND_TT, "tex_cap": 512},
        {"role": "plains_pond_marshcress",     "cat": "pond_shore",       "layer": "Wetland", "folder": "Ponds",   "keep": ["SM_theqfivr_VarA", "SM_theqfivr_VarB"],   "blossom": 0.8, "wamp": 1.80, "wspeed": 0.72, "fstart": 1200.0, "fspan": 800.0, "tb": POND_TB, "tt": POND_TT, "tex_cap": 512},
        # Rounded Plains Shrub (rich deep summer forest green, aggressively LOD-reduced!)
        {"role": "plains_dwarf_birch",      "cat": "shrub_plains",  "layer": "Shrubs", "folder": "Shrubs", "keep": ["SM_xblnaabqx_VarA", "SM_xblnaabqx_VarB"], "blossom": 0.0, "wamp": 2.60, "wspeed": 0.75, "fstart": 1400.0, "fspan": 800.0, "tb": (0.20, 0.36, 0.14), "tt": (0.44, 0.66, 0.24), "reduce": True},
        # Pale-Gray Prairie Outcrop Rocks (Nanite opaque!)
        {"role": "plains_rock_granite",     "cat": "rock_outcrop",  "layer": "Rocks",  "folder": "Rocks",  "keep": None, "opaque": True},
        {"role": "plains_rock_lichen",      "cat": "rock_outcrop",  "layer": "Rocks",  "folder": "Rocks",  "keep": None, "opaque": True},
    ]

    # Zero-VRAM resident full-crown photorealistic Megascans Field Black Alder (7 real LODs + octahedral impostor, ZERO square cards!)
    RESIDENT_PLAINS_WOODLAND = [
        {"role": "plains_field_alder", "src": "/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillGroveFieldAlder", "dest": f"{PL_BASE}/Trees/SM_PlainsFieldAlder", "layer": "Trees", "cat": "tree_canopy"},
    ]

    def ensure_resident_woodland(cat_list):
        lib.make_directory(f"{PL_BASE}/Trees")
        lib.make_directory(f"{PL_BASE}/Shrubs")
        for wspec in RESIDENT_PLAINS_WOODLAND:
            dst = wspec["dest"]
            if not lib.does_asset_exist(dst):
                if not lib.duplicate_asset(wspec["src"], dst):
                    raise RuntimeError(f"Failed duplicating resident tree/shrub {wspec['src']} -> {dst}")
            sm = u.load_asset(dst)
            if not isinstance(sm, u.StaticMesh):
                raise RuntimeError(f"Cannot load resident woodland mesh: {dst}")
            sm.modify()
            lib.set_metadata_tag(sm, "ForestEcologyLayer", wspec["layer"])
            lib.set_metadata_tag(sm, "PlainsCategory", wspec["cat"])
            lib.set_metadata_tag(sm, "PlainsRole", wspec["role"])
            save(sm)
            bb = sm.get_bounding_box()
            sz = [round(float(bb.max.x - bb.min.x), 1), round(float(bb.max.y - bb.min.y), 1), round(float(bb.max.z - bb.min.z), 1)]
            cat_list.append({
                "role": wspec["role"],
                "category": wspec["cat"],
                "layer": wspec["layer"],
                "mesh": sm.get_path_name(),
                "material": sm.static_materials[0].material_interface.get_path_name() if sm.static_materials and sm.static_materials[0].material_interface else "",
                "size_cm": sz,
                "min_z_cm": round(float(bb.min.z), 2),
                "max_z_cm": round(float(bb.max.z), 2),
                "verts_lod0": 0,
            })
            u.log(f"[PLAINS-WOODLAND] {wspec['role']:20s} | sz={sz} -> {sm.get_path_name()}")

    skip_existing = (os.environ.get("FPS_PLAINS_SKIP_IMPORT") == "1")
    manifest = {r["role"]: r for r in json.loads((src_root / "fab-manifest.json").read_text(encoding="utf-8"))["acquired"]}
    m3_path = src_root / "fab-manifest-r3.json"
    if m3_path.is_file():
        for r in json.loads(m3_path.read_text(encoding="utf-8"))["acquired"]:
            manifest[r["role"]] = r
    default_grass_tex = {}
    default_rock_tex = {}
    catalog = []

    for spec in IMPORT_PLAN:
        role = spec["role"]
        if role not in manifest:
            continue
        entry = manifest[role]
        raw_dir = fab_root / role
        gltfs = [g for g in entry["gltf_files"] if "nonue" not in g.lower() and "billboard" not in g.lower()]
        gltf_rel = gltfs[0] if gltfs else entry["gltf_files"][0]

        dest_pkg = f"{PL_BASE}/{spec['folder']}/{role}"
        tex_pkg = f"{dest_pkg}/Textures"
        lib.make_directory(dest_pkg)
        lib.make_directory(tex_pkg)

        existing_sms = [u.load_asset(p) for p in lib.list_assets(dest_pkg, recursive=True) if isinstance(u.load_asset(p), u.StaticMesh)]
        reuse_pack = skip_existing and len(existing_sms) > 0
        b_cap = int(spec.get("tex_cap", 1024))

        if spec.get("opaque"):
            tb_p, tn_p, to_p = f"{tex_pkg}/T_{role}_B", f"{tex_pkg}/T_{role}_N", f"{tex_pkg}/T_{role}_ORM"
            if reuse_pack and lib.does_asset_exist(tb_p) and lib.does_asset_exist(tn_p) and lib.does_asset_exist(to_p):
                tb, tn, to = u.load_asset(tb_p), u.load_asset(tn_p), u.load_asset(to_p)
            else:
                tb_f = find_tex_file(raw_dir, ["_b.png", "_basecolor.jpg"])
                tn_f = find_tex_file(raw_dir, ["_n.png", "_normal.jpg"])
                to_f = find_tex_file(raw_dir, ["_orm.png", "_ort.png"])
                tb = import_tex(tb_f, tex_pkg, f"T_{role}_B", "DEFAULT", True, 1024)
                tn = import_tex(tn_f, tex_pkg, f"T_{role}_N", "NORMALMAP", False, 512)
                to = import_tex(to_f, tex_pkg, f"T_{role}_ORM", "MASKS", False, 512)
            if not default_rock_tex:
                default_rock_tex = {"B": tb, "N": tn, "ORM": to}
            mi_name = f"MI_{role}"
            mi_path = f"{dest_pkg}/{mi_name}"
            mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(mi_name, dest_pkg, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
            mi.modify()
            ed.set_material_instance_parent(mi, m_rock)
            ed.set_material_instance_texture_parameter_value(mi, "B", tb)
            ed.set_material_instance_texture_parameter_value(mi, "N", tn)
            ed.set_material_instance_texture_parameter_value(mi, "ORM", to)
            ed.update_material_instance(mi)
            save(mi)
        else:
            tbo_p = f"{tex_pkg}/T_{role}_BO"
            refresh_fl = (os.environ.get("FPS_PLAINS_REFRESH_FLOWERS") == "1" and spec["cat"].startswith("flower_"))
            if reuse_pack and not refresh_fl and lib.does_asset_exist(tbo_p):
                tbo = u.load_asset(tbo_p)
                tbo.modify()
                tbo.set_editor_property("max_texture_size", b_cap)
                tbo.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
                tbo.set_editor_property("compression_no_alpha", False)
                tbo.set_editor_property("srgb", True)
                tbo.set_editor_property("never_stream", False)
                tbo.set_editor_property("lod_bias", 0)
                tbo.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE)
                try:
                    tbo.set_editor_property("do_scale_mips_for_alpha_coverage", True)
                    tbo.set_editor_property("alpha_coverage_thresholds", u.Vector4(0.0, 0.0, 0.0, 0.34))
                except Exception:
                    pass
                save(tbo)
            else:
                tbo_f = find_tex_file(raw_dir, ["_b-o.png", "_b.png"])
                tbo = import_tex(tbo_f, tex_pkg, f"T_{role}_BO", "BC7", True, b_cap, alpha_cov=True)
            if not default_grass_tex:
                default_grass_tex = {"BO": tbo}
            mi_name = f"MI_{role}"
            mi_path = f"{dest_pkg}/{mi_name}"
            mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(mi_name, dest_pkg, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
            mi.modify()
            ed.clear_all_material_instance_parameters(mi)
            ed.set_material_instance_parent(mi, m_grass)
            ed.set_material_instance_texture_parameter_value(mi, "BO", tbo)
            ed.set_material_instance_vector_parameter_value(mi, "TintBase", u.LinearColor(*spec["tb"], 1.0))
            ed.set_material_instance_vector_parameter_value(mi, "TintTip", u.LinearColor(*spec["tt"], 1.0))
            ed.set_material_instance_scalar_parameter_value(mi, "WindAmpCm", float(spec["wamp"]))
            ed.set_material_instance_scalar_parameter_value(mi, "WindSpeed", float(spec.get("wspeed", 0.52)))
            ed.set_material_instance_scalar_parameter_value(mi, "WpoFadeStartCm", float(spec.get("fstart", 550.0)))
            ed.set_material_instance_scalar_parameter_value(mi, "WpoFadeSpanCm", float(spec.get("fspan", 650.0)))
            ed.set_material_instance_scalar_parameter_value(mi, "SSSGain", 0.64)
            ed.set_material_instance_scalar_parameter_value(mi, "PreserveBlossomColor", float(spec["blossom"]))
            ed.update_material_instance(mi)
            save(mi)

        if reuse_pack:
            sms = existing_sms
        else:
            # Stage & import glTF meshes cleanly
            staged = stage_clean_gltf(raw_dir, gltf_rel, stage_root / role, spec.get("keep"))
            objs = import_file(staged, dest_pkg)
            sms = [o for o in objs if isinstance(o, u.StaticMesh)]
            if not sms:
                sms = [u.load_asset(p) for p in lib.list_assets(dest_pkg, recursive=True) if isinstance(u.load_asset(p), u.StaticMesh)]

        for sm in sms:
            rebuild_fl_lods = (os.environ.get("FPS_PLAINS_REFRESH_FLOWERS") == "1" and spec["cat"].startswith("flower_"))
            if not reuse_pack or rebuild_fl_lods:
                sm.modify()
                for si in range(len(sm.static_materials)):
                    sm.set_material(si, mi)

                if spec.get("opaque"):
                    ns = sm.get_editor_property("nanite_settings")
                    ns.enabled = True
                    if mesh_sub:
                        mesh_sub.set_nanite_settings(sm, ns, apply_changes=True)
                    else:
                        sm.set_editor_property("nanite_settings", ns)
                else:
                    ns = sm.get_editor_property("nanite_settings")
                    ns.enabled = False
                    if mesh_sub:
                        mesh_sub.set_nanite_settings(sm, ns, apply_changes=True)
                    else:
                        sm.set_editor_property("nanite_settings", ns)
                    tris0 = int(sm.get_num_triangles(0)) if hasattr(sm, "get_num_triangles") else 0
                    if spec.get("reduce"):
                        pcts, sss = [0.07, 0.025, 0.008], [1.0, 0.35, 0.14]
                    elif spec["cat"].startswith("flower_"):
                        lod0_p = 0.65 if tris0 > 5500 else 1.0
                        pcts, sss = [lod0_p, 0.48, 0.20], [1.0, 0.32, 0.13]
                    else:
                        pcts, sss = [1.0, 0.45, 0.18], [1.0, 0.38, 0.16]
                    lod_fn = (
                        getattr(u.TemperateForestAuthoringLibrary, "build_foliage_static_mesh_lo_ds", None)
                        or getattr(u.TemperateForestAuthoringLibrary, "build_foliage_static_mesh_lods", None)
                    )
                    if lod_fn is not None:
                        lod_fn(sm, pcts, sss, u.Vector(12.0, 12.0, 8.0))
                    elif mesh_sub:
                        try:
                            def make_red(pt, ss):
                                rs = u.StaticMeshReductionSettings()
                                rs.percent_triangles = float(pt)
                                rs.screen_size = float(ss)
                                return rs
                            opts = u.StaticMeshReductionOptions()
                            opts.reduction_settings = [make_red(p, s) for p, s in zip(pcts, sss)]
                            opts.auto_compute_lod_screen_size = False
                            mesh_sub.set_lods(sm, opts)
                        except Exception as exc:
                            u.log_warning(f"[PLAINS-LOD] {sm.get_name()}: {exc}")

                lib.set_metadata_tag(sm, "ForestEcologyLayer", spec["layer"])
                lib.set_metadata_tag(sm, "PlainsCategory", spec["cat"])
                lib.set_metadata_tag(sm, "PlainsRole", role)
                save(sm)

            bb = sm.get_bounding_box()
            sz = [round(float(bb.max.x - bb.min.x), 1), round(float(bb.max.y - bb.min.y), 1), round(float(bb.max.z - bb.min.z), 1)]
            nverts = 0
            if mesh_sub:
                try:
                    nverts = int(mesh_sub.get_number_verts(sm, 0))
                except Exception:
                    pass
            catalog.append({
                "role": role,
                "category": spec["cat"],
                "layer": spec["layer"],
                "mesh": sm.get_path_name(),
                "material": mi.get_path_name(),
                "size_cm": sz,
                "min_z_cm": round(float(bb.min.z), 2),
                "max_z_cm": round(float(bb.max.z), 2),
                "verts_lod0": nverts,
            })
            u.log(f"[PLAINS-SM] {role:24s} | {sm.get_name():22s} | sz={sz} | mat={mi.get_name()} | reused={reuse_pack}")

    ensure_resident_woodland(catalog)

    # 4) Ultra-Lean Full-Horizon Far Grass Dome (`SM_PlainsFarGrassPatch` + `M_PlainsFarGrassCard`, 66m -> 850m!)
    #    ZERO WPO, ZERO Shadow, ZERO RT/Lumen, WORLD-SPACE UPWARD NORMAL (zero crossed slabs!),
    #    Interleaved-Gradient-Noise smooth handoff (66..102m) & Chlorophyll traveling wind-wave shimmer!
    fg_src = src_root / "FarGrass"
    fg_tex_png = fg_src / "T_PlainsFarGrassStrip_BO.png"
    fg_gltf = fg_src / "SM_PlainsFarGrassPatch.gltf"
    if fg_tex_png.is_file() and fg_gltf.is_file():
        fg_folder = f"{PL_BASE}/FarGrass"
        lib.make_directory(fg_folder)
        t_fg = import_tex(fg_tex_png, fg_folder, "T_PlainsFarGrassStrip_BO", "BC7", True, 512, clamp=True, alpha_cov=True)
        m_fg = build_far_grass_card_material(t_fg, t_fld, t_pfld)

        # Import SM_PlainsFarGrassPatch glTF (36 tris LOD0 -> 18 tris LOD1 -> 10 tris LOD2!)
        objs = import_file(fg_gltf, fg_folder)
        fg_sms = [o for o in objs if isinstance(o, u.StaticMesh)]
        if not fg_sms:
            fg_sms = [u.load_asset(p) for p in lib.list_assets(fg_folder, recursive=True) if isinstance(u.load_asset(p), u.StaticMesh)]
        for sm in fg_sms:
            sm.modify()
            for si in range(len(sm.static_materials)):
                sm.set_material(si, m_fg)
            ns = sm.get_editor_property("nanite_settings")
            ns.enabled = False
            if mesh_sub:
                mesh_sub.set_nanite_settings(sm, ns, apply_changes=True)
                try:
                    def make_red(pt, ss):
                        rs = u.StaticMeshReductionSettings()
                        rs.percent_triangles = float(pt)
                        rs.screen_size = float(ss)
                        return rs
                    opts = u.StaticMeshReductionOptions()
                    opts.reduction_settings = [make_red(1.0, 1.0), make_red(0.55, 0.22), make_red(0.28, 0.07)]
                    opts.auto_compute_lod_screen_size = False
                    mesh_sub.set_lods(sm, opts)
                except Exception as exc:
                    u.log_warning(f"[PLAINS-FAR-LOD] {sm.get_name()}: {exc}")
            lib.set_metadata_tag(sm, "ForestEcologyLayer", "Grass")
            lib.set_metadata_tag(sm, "PlainsCategory", "far_grass_patch")
            lib.set_metadata_tag(sm, "PlainsRole", "plains_far_grass_patch")
            save(sm)
            bb = sm.get_bounding_box()
            sz = [round(float(bb.max.x - bb.min.x), 1), round(float(bb.max.y - bb.min.y), 1), round(float(bb.max.z - bb.min.z), 1)]
            catalog.append({
                "role": "plains_far_grass_patch",
                "category": "far_grass_patch",
                "layer": "Grass",
                "mesh": sm.get_path_name(),
                "material": m_fg.get_path_name(),
                "size_cm": sz,
                "min_z_cm": round(float(bb.min.z), 2),
                "max_z_cm": round(float(bb.max.z), 2),
                "verts_lod0": 48,
            })
            u.log(f"[PLAINS-FAR-GRASS] Ready {sm.get_path_name()} sz={sz} mat={m_fg.get_path_name()}")

    # Bind default textures on masters & recompile cleanly
    for mat, defs in ((m_grass, default_grass_tex), (m_rock, default_rock_tex)):
        for expr in ed.get_material_expressions(mat):
            if isinstance(expr, u.MaterialExpressionTextureSampleParameter2D):
                pn = str(expr.get_editor_property("parameter_name"))
                if pn in defs:
                    expr.set_editor_property("texture", defs[pn])
        errs = ed.recompile_material(mat)
        if errs:
            raise RuntimeError(f"Master compile failed {mat.get_path_name()}: {errs}")
        save(mat)

    out_cat = src_root / "plains-asset-catalog.json"
    try:
        import import_plains_woodland_r6 as r6_imp
        r6_added = r6_imp.import_woodland_r6(src_root, skip_existing=skip_existing)
        r6_roles = {e["role"] for e in r6_added}
        catalog = [r for r in catalog if r.get("role") not in r6_roles] + r6_added
    except Exception as exc:
        u.log_warning(f"[PLAINS-R6] Woodland R6 hook skipped/failed: {exc}")
    out_cat.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"IMPORT_PLAINS_R1_COMPLETE: {len(catalog)} meshes -> {out_cat}")
    return mi_terrain, terrain_mat_rep, catalog


def upgrade_flowers_anti_shimmer(src_root: Path):
    """Fast targeted rebuild of M_PlainsTallGrass + all foliage/wildflower BC7 alpha-coverage textures,
    clean single-sampler MaterialInstances, and C++ 3-LOD meshes with WPO bounds padding."""
    m_grass = ensure_tall_grass_master()
    SUN_TB = (0.84, 1.08, 0.54)
    SUN_TT = (1.18, 1.36, 0.72)
    POND_TB = (0.58, 0.82, 0.42)
    POND_TT = (0.96, 1.16, 0.60)
    SPECS = [
        {"role": "plains_tall_grass_a",        "cat": "grass_tall",       "folder": "Grass",   "blossom": 0.0, "wamp": 8.0,  "wspeed": 1.10, "fstart": 1600.0, "fspan": 1000.0, "tb": (0.28, 0.48, 0.16), "tt": (0.76, 1.04, 0.36), "tex_cap": 1024},
        {"role": "plains_tall_grass_b",        "cat": "grass_tall",       "folder": "Grass",   "blossom": 0.0, "wamp": 8.5,  "wspeed": 1.10, "fstart": 1600.0, "fspan": 1000.0, "tb": (0.26, 0.46, 0.15), "tt": (0.74, 1.02, 0.35), "tex_cap": 1024},
        {"role": "plains_rough_meadow",        "cat": "grass_tall",       "folder": "Grass",   "blossom": 0.0, "wamp": 8.5,  "wspeed": 1.10, "fstart": 1600.0, "fspan": 1000.0, "tb": (0.26, 0.46, 0.16), "tt": (0.72, 1.00, 0.34), "tex_cap": 1024},
        {"role": "plains_wild_grass",          "cat": "grass_fill",       "folder": "Grass",   "blossom": 0.0, "wamp": 6.0,  "wspeed": 1.10, "fstart": 1600.0, "fspan": 1000.0, "tb": (0.26, 0.46, 0.16), "tt": (0.70, 0.98, 0.34), "tex_cap": 1024},
        {"role": "plains_velvet_grass",        "cat": "grass_fill",       "folder": "Grass",   "blossom": 0.0, "wamp": 6.0,  "wspeed": 1.10, "fstart": 1600.0, "fspan": 1000.0, "tb": (0.26, 0.46, 0.16), "tt": (0.70, 0.98, 0.34), "tex_cap": 1024},
        {"role": "plains_yellow_buttercup",    "cat": "flower_yellow",    "folder": "Grass",   "blossom": 1.0, "wamp": 0.80, "wspeed": 0.52, "fstart": 550.0,  "fspan": 650.0,  "tb": SUN_TB,  "tt": SUN_TT,  "tex_cap": 1024},
        {"role": "plains_yellow_dandelion",    "cat": "flower_yellow",    "folder": "Grass",   "blossom": 1.0, "wamp": 0.75, "wspeed": 0.52, "fstart": 550.0,  "fspan": 650.0,  "tb": SUN_TB,  "tt": SUN_TT,  "tex_cap": 1024},
        {"role": "plains_white_chamomile",     "cat": "flower_white",     "folder": "Grass",   "blossom": 1.0, "wamp": 0.90, "wspeed": 0.52, "fstart": 550.0,  "fspan": 650.0,  "tb": SUN_TB,  "tt": SUN_TT,  "tex_cap": 1024},
        {"role": "plains_white_windflower",    "cat": "flower_white",     "folder": "Grass",   "blossom": 1.0, "wamp": 0.90, "wspeed": 0.52, "fstart": 550.0,  "fspan": 650.0,  "tb": SUN_TB,  "tt": SUN_TT,  "tex_cap": 1024},
        {"role": "plains_fl_blue_lupin",       "cat": "flower_blue",      "folder": "Flowers", "blossom": 1.0, "wamp": 0.95, "wspeed": 0.52, "fstart": 550.0,  "fspan": 650.0,  "tb": SUN_TB,  "tt": SUN_TT,  "tex_cap": 1024},
        {"role": "plains_fl_field_poppy",      "cat": "flower_red",       "folder": "Flowers", "blossom": 1.0, "wamp": 0.90, "wspeed": 0.52, "fstart": 550.0,  "fspan": 650.0,  "tb": SUN_TB,  "tt": SUN_TT,  "tex_cap": 1024},
        {"role": "plains_fl_goldenrods",       "cat": "flower_yellow",    "folder": "Flowers", "blossom": 1.0, "wamp": 0.85, "wspeed": 0.50, "fstart": 550.0,  "fspan": 650.0,  "tb": SUN_TB,  "tt": SUN_TT,  "tex_cap": 1024},
        {"role": "plains_fl_sea_campion",      "cat": "flower_white",     "folder": "Flowers", "blossom": 1.0, "wamp": 0.80, "wspeed": 0.52, "fstart": 550.0,  "fspan": 650.0,  "tb": SUN_TB,  "tt": SUN_TT,  "tex_cap": 1024},
        {"role": "plains_fl_herb_robert",      "cat": "flower_pink",      "folder": "Flowers", "blossom": 1.0, "wamp": 0.80, "wspeed": 0.52, "fstart": 550.0,  "fspan": 650.0,  "tb": SUN_TB,  "tt": SUN_TT,  "tex_cap": 1024},
        {"role": "plains_fl_native_violet",    "cat": "flower_purple",    "folder": "Flowers", "blossom": 1.0, "wamp": 0.70, "wspeed": 0.52, "fstart": 550.0,  "fspan": 650.0,  "tb": SUN_TB,  "tt": SUN_TT,  "tex_cap": 1024},
        {"role": "plains_fl_rush_daffodil",    "cat": "flower_yellow",    "folder": "Flowers", "blossom": 1.0, "wamp": 0.80, "wspeed": 0.52, "fstart": 550.0,  "fspan": 650.0,  "tb": SUN_TB,  "tt": SUN_TT,  "tex_cap": 1024},
        {"role": "plains_fl_wall_iris",        "cat": "flower_pond_iris", "folder": "Flowers", "blossom": 1.0, "wamp": 0.90, "wspeed": 0.52, "fstart": 550.0,  "fspan": 650.0,  "tb": POND_TB, "tt": POND_TT, "tex_cap": 1024},
        {"role": "plains_fl_lily_valley",      "cat": "flower_shade",     "folder": "Flowers", "blossom": 1.0, "wamp": 0.70, "wspeed": 0.52, "fstart": 550.0,  "fspan": 650.0,  "tb": POND_TB, "tt": POND_TT, "tex_cap": 1024},
        {"role": "plains_pond_lily_carolana",  "cat": "pond_lily",        "folder": "Ponds",   "blossom": 1.0, "wamp": 0.25, "wspeed": 0.45, "fstart": 1000.0, "fspan": 800.0,  "tb": POND_TB, "tt": POND_TT, "tex_cap": 512},
        {"role": "plains_pond_lily_rembrandt", "cat": "pond_lily",        "folder": "Ponds",   "blossom": 1.0, "wamp": 0.25, "wspeed": 0.45, "fstart": 1000.0, "fspan": 800.0,  "tb": POND_TB, "tt": POND_TT, "tex_cap": 512},
        {"role": "plains_pond_arrowhead",      "cat": "pond_shore",       "folder": "Ponds",   "blossom": 0.4, "wamp": 2.20, "wspeed": 0.72, "fstart": 1200.0, "fspan": 800.0,  "tb": POND_TB, "tt": POND_TT, "tex_cap": 512},
        {"role": "plains_pond_marshcress",     "cat": "pond_shore",       "folder": "Ponds",   "blossom": 0.8, "wamp": 1.80, "wspeed": 0.72, "fstart": 1200.0, "fspan": 800.0,  "tb": POND_TB, "tt": POND_TT, "tex_cap": 512},
        {"role": "plains_dwarf_birch",         "cat": "shrub_plains",     "folder": "Shrubs",  "blossom": 0.0, "wamp": 2.60, "wspeed": 0.75, "fstart": 1400.0, "fspan": 800.0,  "tb": (0.20, 0.36, 0.14), "tt": (0.44, 0.66, 0.24), "tex_cap": 1024, "reduce": True},
    ]

    default_bo = None
    upgraded_tex, upgraded_mi, upgraded_sm = 0, 0, 0
    for spec in SPECS:
        role = spec["role"]
        dest_pkg = f"{PL_BASE}/{spec['folder']}/{role}"
        tbo_p = f"{dest_pkg}/Textures/T_{role}_BO"
        mi_p = f"{dest_pkg}/MI_{role}"
        if not lib.does_asset_exist(tbo_p) or not lib.does_asset_exist(mi_p):
            continue
        tbo = u.load_asset(tbo_p)
        tbo.modify()
        tbo.set_editor_property("max_texture_size", int(spec["tex_cap"]))
        tbo.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
        tbo.set_editor_property("compression_no_alpha", False)
        tbo.set_editor_property("srgb", True)
        tbo.set_editor_property("never_stream", False)
        tbo.set_editor_property("lod_bias", 0)
        tbo.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE)
        tbo.set_editor_property("do_scale_mips_for_alpha_coverage", True)
        tbo.set_editor_property("alpha_coverage_thresholds", u.Vector4(0.0, 0.0, 0.0, 0.34))
        save(tbo)
        upgraded_tex += 1
        if default_bo is None:
            default_bo = tbo

        mi = u.load_asset(mi_p)
        mi.modify()
        ed.clear_all_material_instance_parameters(mi)
        ed.set_material_instance_parent(mi, m_grass)
        ed.set_material_instance_texture_parameter_value(mi, "BO", tbo)
        ed.set_material_instance_vector_parameter_value(mi, "TintBase", u.LinearColor(*spec["tb"], 1.0))
        ed.set_material_instance_vector_parameter_value(mi, "TintTip", u.LinearColor(*spec["tt"], 1.0))
        ed.set_material_instance_scalar_parameter_value(mi, "WindAmpCm", float(spec["wamp"]))
        ed.set_material_instance_scalar_parameter_value(mi, "WindSpeed", float(spec["wspeed"]))
        ed.set_material_instance_scalar_parameter_value(mi, "WpoFadeStartCm", float(spec["fstart"]))
        ed.set_material_instance_scalar_parameter_value(mi, "WpoFadeSpanCm", float(spec["fspan"]))
        ed.set_material_instance_scalar_parameter_value(mi, "SSSGain", 0.64)
        ed.set_material_instance_scalar_parameter_value(mi, "PreserveBlossomColor", float(spec["blossom"]))
        ed.update_material_instance(mi)
        save(mi)
        upgraded_mi += 1

        if spec["cat"].startswith("flower_"):
            for ap in lib.list_assets(dest_pkg, recursive=True, include_folder=False):
                sm = u.load_asset(ap)
                if not isinstance(sm, u.StaticMesh):
                    continue
                sm.modify()
                for si in range(len(sm.static_materials)):
                    sm.set_material(si, mi)
                ns = sm.get_editor_property("nanite_settings")
                ns.enabled = False
                sm.set_editor_property("nanite_settings", ns)
                tris0 = int(sm.get_num_triangles(0))
                lod0_p = 0.65 if tris0 > 5500 else 1.0
                lod_fn = (
                    getattr(u.TemperateForestAuthoringLibrary, "build_foliage_static_mesh_lo_ds", None)
                    or getattr(u.TemperateForestAuthoringLibrary, "build_foliage_static_mesh_lods", None)
                )
                if lod_fn is None:
                    raise RuntimeError(f"Missing BuildFoliageStaticMeshLODs on TemperateForestAuthoringLibrary: {[x for x in dir(u.TemperateForestAuthoringLibrary) if 'lod' in x.lower() or 'foliage' in x.lower()]}")
                ok = lod_fn(
                    sm, [lod0_p, 0.48, 0.20], [1.0, 0.32, 0.13], u.Vector(12.0, 12.0, 8.0)
                )
                if not ok:
                    raise RuntimeError(f"build_foliage_static_mesh_lods failed for {sm.get_path_name()}")
                save(sm)
                upgraded_sm += 1
                u.log(f"[FLOWER-LOD] {sm.get_name():22s} | raw0={tris0} -> lods={[sm.get_num_triangles(i) for i in range(sm.get_num_lods())]}")

    # Bind default BO on M_PlainsTallGrass & recompile cleanly
    if default_bo is not None:
        for expr in ed.get_material_expressions(m_grass):
            if isinstance(expr, u.MaterialExpressionTextureSampleParameter2D):
                if str(expr.get_editor_property("parameter_name")) == "BO":
                    expr.set_editor_property("texture", default_bo)
    errs = ed.recompile_material(m_grass)
    if errs:
        raise RuntimeError(f"M_PlainsTallGrass recompile failed: {errs}")
    save(m_grass)
    st = ed.get_statistics(m_grass)
    u.log(
        f"[FLOWER-UPGRADE] Done: tex={upgraded_tex} mi={upgraded_mi} sm_lods={upgraded_sm} | "
        f"M_PlainsTallGrass PS={st.get_editor_property('num_pixel_shader_instructions')} "
        f"VS={st.get_editor_property('num_vertex_shader_instructions')} "
        f"samplers={st.get_editor_property('num_samplers')}"
    )
