"""Headless UE 5.8 authoring script for Shield Kinetic Impact VFX (Option A: grounded optical air-refraction + crisp cool-silver wind-shear edge).

Storage contract (FPSGAME):
  - Editable script: D:/FPS3D/FPSGAME/SourceAssets/Weapons/Shields/WoodenBuckler/FX/author_shield_fx_assets.py
  - Formal UE assets: /Game/Weapons/Shields/WoodenBuckler20261128/FX/ (already covered by DefaultGame.ini +DirectoriesToAlwaysCook)
      * M_ShieldKineticWave  (shared single-PSO translucent optical refraction + cool silver-gray wind-shear crest)
      * SM_ShieldSlam_FanArc (280 tris, 120-deg cupped 3D swept air-plow shell + trailing slipstream wake, zero collision)
      * SM_ShieldBash_Dome   (192 tris, 3D forward-projecting concussive parabolic shock-cup, zero collision)
  - Receipt: F:/FPSGAMEData/ArtProduction/WoodenBucklerShieldFXV1_20261130/fx_assets_receipt.json
"""
import hashlib
import json
import math
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
DEST = "/Game/Weapons/Shields/WoodenBuckler20261128/FX"
RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/WoodenBucklerChargeFXAnd3PV1_20261130/fx_assets_receipt.json")
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
REVISION = "WoodenBucklerShieldFXV2_20261130"

HEAT_NORMAL_TEX = "/Game/Realistic_Starter_VFX_Pack_Vol2/Textures/T_NoiseNormal_A"
WISP_TEX = "/Game/Realistic_Starter_VFX_Pack_Vol2/Textures/T_Smoke_Wisp"

EAL = u.EditorAssetLibrary
LIB = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()


def disk_path(asset_path: str) -> Path:
    return ROOT / "Content" / (asset_path.split(".")[0].removeprefix("/Game/") + ".uasset")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def create_or_reset_material(name: str):
    ap = f"{DEST}/{name}"
    if EAL.does_asset_exist(ap):
        mat = u.load_asset(ap)
        for old in list(LIB.get_material_expressions(mat)):
            LIB.delete_material_expression(mat, old)
    else:
        mat = TOOLS.create_asset(name, DEST, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating/loading material: {ap}")
    return mat


def make_helpers(mat, label: str):
    def node(cls, **props):
        n = LIB.create_material_expression(mat, cls)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def wire(src, ch, dst, pin):
        if not LIB.connect_material_expressions(src, ch, dst, pin):
            raise RuntimeError(f"{label} wire failed -> {pin}")

    def out(src, ch, prop):
        if not LIB.connect_material_property(src, ch, prop):
            raise RuntimeError(f"{label} output failed -> {prop}")

    def scalar(name, val):
        return node(u.MaterialExpressionScalarParameter, parameter_name=name, default_value=float(val))

    def custom(code: str, inputs: dict, kind=u.CustomMaterialOutputType.CMOT_FLOAT1):
        n = node(u.MaterialExpressionCustom)
        n.set_editor_property("code", code)
        n.set_editor_property("output_type", kind)
        pins = []
        for k in inputs:
            p = u.CustomInput()
            p.set_editor_property("input_name", k)
            pins.append(p)
        n.set_editor_property("inputs", pins)
        for k, (expr, ch) in inputs.items():
            wire(expr, ch, n, k)
        return n

    return node, wire, out, scalar, custom


def build_shield_kinetic_wave_material():
    """Shared single-PSO optical air-refraction + crisp cool-silver wind-shear edge material (Option A)."""
    mat = create_or_reset_material("M_ShieldKineticWave")
    for k, v in dict(
        blend_mode=u.BlendMode.BLEND_TRANSLUCENT,
        shading_model=u.MaterialShadingModel.MSM_UNLIT,
        two_sided=True,
        disable_depth_test=False,
        refraction_method=u.RefractionMode.RM_INDEX_OF_REFRACTION,
        translucency_pass=u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        refraction_depth_bias=2.0,
        enable_responsive_aa=True,
        output_translucent_velocity=False,
        is_translucency_velocity_from_depth=False,
    ).items():
        mat.set_editor_property(k, v)

    noise_n = u.load_asset(HEAT_NORMAL_TEX)
    wisp_tex = u.load_asset(WISP_TEX)
    if not noise_n:
        raise RuntimeError("Missing shared normal noise texture: " + HEAT_NORMAL_TEX)
    if not wisp_tex:
        raise RuntimeError("Missing shared wisp texture: " + WISP_TEX)

    node, wire, out, scalar, custom = make_helpers(mat, "M_ShieldKineticWave")
    uv = node(u.MaterialExpressionTextureCoordinate)
    cam_vec = node(u.MaterialExpressionCameraVectorWS)
    wnorm = node(u.MaterialExpressionVertexNormalWS)
    pix_depth = node(u.MaterialExpressionPixelDepth)
    eye_inv = node(u.MaterialExpressionEyeAdaptationInverse)

    p_sweep = scalar("SweepHead", 1.35)
    p_age = scalar("AgeNorm", 0.22)
    p_fade = scalar("Fade", 1.0)
    p_refr = scalar("RefractionStrength", 0.068)
    p_edge = scalar("EdgeStrength", 0.56)
    p_dome = scalar("ModeDome", 0.0)
    p_wake = scalar("ModeWake", 0.0)
    p_seed = scalar("Seed", 0.17)

    # Dual scrolling air-turbulence UVs (integer-tileable along UV.x so 360-deg dome/wake has zero seam).
    # ModeWake > 0.5 scrolls +UV.y with continuous Age phase so aerodynamic slipstream streaks whip backward
    # from the buckler rim (v=1) down the trailing flanks (v=0) in sync with accelerating charge velocity!
    uv_n1 = custom(
        """float isWake = step(0.5, ModeWake);
float2 baseUV = float2(UV.x * 4.0 - Age * 1.85 + Seed, UV.y * 2.6 - Age * 2.35 + Seed * 0.7);
float2 wakeUV = float2(UV.x * 6.0 + Seed, UV.y * 1.35 + Age * 2.40 + Seed * 0.7);
return lerp(baseUV, wakeUV, isWake);""",
        {"UV": (uv, ""), "Age": (p_age, ""), "Seed": (p_seed, ""), "ModeWake": (p_wake, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT2,
    )
    uv_n2 = custom(
        """float isWake = step(0.5, ModeWake);
float2 baseUV = float2(UV.x * 9.0 - Age * 3.10 + Seed * 1.9, UV.y * 5.2 - Age * 3.60 - Seed * 0.5);
float2 wakeUV = float2(UV.x * 13.0 + Seed * 1.9, UV.y * 2.40 + Age * 4.10 - Seed * 0.5);
return lerp(baseUV, wakeUV, isWake);""",
        {"UV": (uv, ""), "Age": (p_age, ""), "Seed": (p_seed, ""), "ModeWake": (p_wake, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT2,
    )
    uv_wisp = custom(
        """float isWake = step(0.5, ModeWake);
float2 baseUV = float2(UV.x * 3.0 - Age * 1.55 + Seed * 1.3, UV.y * 2.8 - Age * 1.25);
float2 wakeUV = float2(UV.x * 5.0 + Seed * 1.3, UV.y * 1.15 + Age * 2.05);
return lerp(baseUV, wakeUV, isWake);""",
        {"UV": (uv, ""), "Age": (p_age, ""), "Seed": (p_seed, ""), "ModeWake": (p_wake, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT2,
    )

    samp_n1 = node(u.MaterialExpressionTextureSample, texture=noise_n, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    samp_n2 = node(u.MaterialExpressionTextureSample, texture=noise_n, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    samp_wisp = node(u.MaterialExpressionTextureSample, texture=wisp_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    wire(uv_n1, "", samp_n1, "UVs")
    wire(uv_n2, "", samp_n2, "UVs")
    wire(uv_wisp, "", samp_wisp, "UVs")

    # Blended distortion normal (stronger along the sharp leading shock ridge, gentle atmospheric shimmer in wake).
    blend_n = custom(
        """float crest = smoothstep(0.58, 0.88, UV.y) * (1.0 - smoothstep(0.93, 1.0, UV.y));
float gain = 0.36 + 0.64 * crest;
float3 n = float3((A.xy * 0.62 + B.xy * 0.42) * gain, max(0.50, A.z));
return normalize(n);""",
        {"UV": (uv, ""), "A": (samp_n1, "RGB"), "B": (samp_n2, "RGB")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )

    # Pack (RefrMask, VisMask, CrestRatio) into float3 so shared geometry/sweep math runs ONCE per pixel.
    masks = custom(
        """float u = UV.x;
float v = UV.y;
float age = saturate(Age);
float fade = saturate(Fade);
float isDome = step(0.5, ModeDome);
float isWake = step(0.5, ModeWake);

// Angular reveal for 120-deg swept FanArc vs seamless 360-deg BashDome / ChargeWake.
float horn = smoothstep(0.0, 0.14, u) * (1.0 - smoothstep(0.86, 1.0, u));
float head = 1.0 - smoothstep(SweepHead - 0.16, SweepHead, u);
float tailStart = max(0.0, age * 0.74 - 0.16);
float tail = smoothstep(tailStart, tailStart + 0.24, u);
float arcMask = lerp(horn * head * tail, 1.0, max(isDome, isWake));

// Smooth refraction envelope (feathers cleanly to exact 0 at v=0 & v=1 so ZERO hard box edge ever appears!).
float refrFan = smoothstep(0.02, 0.36, v) * (1.0 - smoothstep(0.82, 0.995, v));
float refrDome = smoothstep(0.04, 0.28, v) * (1.0 - smoothstep(0.86, 0.995, v));
float refrChord = lerp(refrFan, refrDome, isDome);

// Razor-crisp compressed-air leading hairline crest + secondary wind-shear ribbon (never a thick milky band!).
float crestFan = smoothstep(0.76, 0.90, v) * (1.0 - smoothstep(0.92, 0.995, v));
float crestDome = smoothstep(0.78, 0.90, v) * (1.0 - smoothstep(0.92, 0.995, v));
float crestChord = lerp(crestFan, crestDome, isDome);

// Fine streaked slipstream wake peeling behind the shock front (much subtler than the razor crest).
float wakeFan = smoothstep(0.16, 0.68, v) * (1.0 - smoothstep(0.82, 0.96, v));
float wakeDome = smoothstep(0.42, 0.78, v) * (1.0 - smoothstep(0.84, 0.95, v));
float wakeChord = lerp(wakeFan, wakeDome, isDome);

// Fine directional wind-shear filaments (breaks smooth band into aerodynamic air-striations!).
float turb = saturate(0.5 + 0.5 * (A.x * 0.55 + B.y * 0.65));
float wisp = saturate(W.r);
float streaks = saturate(0.5 + 0.5 * sin(v * 34.0 - age * 14.0 + A.x * 4.2 + B.x * 2.4));
float fineFilaments = lerp(wisp * 0.55 + turb * 0.45, streaks * (0.45 + 0.55 * wisp), 0.58);

// Organic tearing erosion as the wave dissipates (filaments shred apart instead of uniform alpha fade).
float lo = lerp(0.16, 0.72, age);
float hi = lerp(0.58, 0.97, age);
float shear = smoothstep(lo, hi, fineFilaments);
float sharpCrest = smoothstep(lerp(0.10, 0.62, age), lerp(0.46, 0.94, age), 0.28 + fineFilaments * 0.88);

// Camera near-fade (zero 1P blinding) + view stability across 1P & 3P.
float nearFade = smoothstep(26.0, 58.0, PixDepth);
float ndv = abs(dot(normalize(CamVec), normalize(WNorm)));
float viewTerm = lerp(0.62, 1.0, pow(saturate(ndv), 0.40));
float env = arcMask * nearFade * viewTerm * fade;

// Hero = optical air refraction; visible layer = crisp thin cool-silver shock hairline + gossamer wind streaks.
float refrMask = env * refrChord * (0.66 + 0.34 * turb);
float crestVis = crestChord * (0.26 + 0.74 * sharpCrest);
float wakeVis = wakeChord * shear * (0.12 + 0.16 * streaks);
float visMask = env * (crestVis * 0.68 + wakeVis);
float crestRatio = saturate(crestVis / max(0.001, crestVis + wakeVis * 1.4));

// ModeWake (Shield Charge continuous aerodynamic bow-shroud):
// SweepHead carries SpeedAlpha [0..1] (launch=0.15 -> peak=1.0), Age is continuous flow scroll phase.
// Longitudinal wind-shear ribbons stream backward off the buckler rim (v=1 -> v=0) with ZERO solid pipe/hoop look!
if (isWake > 0.5)
{
    float spd = saturate(SweepHead);
    float tailClip = lerp(0.40, 0.04, spd);
    float longEnv = smoothstep(tailClip, min(0.92, tailClip + 0.34), v) * (1.0 - smoothstep(0.90, 0.995, v));
    float bowRim = smoothstep(0.75, 0.90, v) * (1.0 - smoothstep(0.93, 0.995, v));
    // Distinct circumferential aerodynamic slipstream flutes (7 primary + 11 fine) broken by flowing noise wisps.
    float ang = u * 6.2831853;
    float fluteA = saturate(0.5 + 0.5 * sin(ang * 7.0 + A.x * 2.6 + B.x * 1.4));
    float fluteB = saturate(0.5 + 0.5 * cos(ang * 11.0 - B.y * 2.4 + A.y * 1.8));
    float ribbon = pow(saturate(fluteA * 0.65 + fluteB * 0.45), 1.65) * (0.35 + 0.65 * wisp);
    // Soften bottom-most edge so wake floats cleanly above floor, and soften close-to-eye pixels for crisp 1P visibility.
    float floorSoft = smoothstep(-0.98, -0.35, sin(ang));
    float wakeNear = smoothstep(38.0, 102.0, PixDepth);
    float wakeView = lerp(0.48, 1.0, pow(saturate(ndv), 0.38));
    float wEnv = wakeNear * wakeView * fade * floorSoft;
    float wRefr = wEnv * longEnv * (0.50 + 0.50 * turb) * (0.48 + 0.52 * spd);
    float wBow = bowRim * (0.36 + 0.64 * smoothstep(0.16, 0.76, turb * 0.6 + wisp * 0.4)) * (0.48 + 0.52 * spd);
    float wRib = longEnv * smoothstep(lerp(0.38, 0.20, spd), 0.86, ribbon) * (0.44 + 0.56 * spd);
    refrMask = saturate(wRefr);
    visMask = saturate(wEnv * (wBow * 0.48 + wRib * 0.52));
    crestRatio = saturate(wBow / max(0.001, wBow + wRib * 1.15));
}
return float3(saturate(refrMask), saturate(visMask), crestRatio);""",
        {
            "UV": (uv, ""),
            "Age": (p_age, ""),
            "Fade": (p_fade, ""),
            "SweepHead": (p_sweep, ""),
            "ModeDome": (p_dome, ""),
            "ModeWake": (p_wake, ""),
            "PixDepth": (pix_depth, ""),
            "CamVec": (cam_vec, ""),
            "WNorm": (wnorm, ""),
            "A": (samp_n1, "RGB"),
            "B": (samp_n2, "RGB"),
            "W": (samp_wisp, "RGB"),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )

    refr_raw = custom("return M.x;", {"M": (masks, "")})
    vis_raw = custom("return M.y;", {"M": (masks, "")})

    df_refr = node(u.MaterialExpressionDepthFade, fade_distance_default=18.0)
    df_refr_pin = str(LIB.get_material_expression_input_names(df_refr)[0])
    wire(refr_raw, "", df_refr, df_refr_pin)

    df_vis = node(u.MaterialExpressionDepthFade, fade_distance_default=18.0)
    df_vis_pin = str(LIB.get_material_expression_input_names(df_vis)[0])
    wire(vis_raw, "", df_vis, df_vis_pin)

    # Calibrated directly for C++ runtime parameters (RefractionStrength ~0.060..0.096, EdgeStrength ~0.46..0.79).
    ior = custom("return 1.0 + R * (S * 1.55);", {"R": (df_refr, ""), "S": (p_refr, "")})
    opacity = custom(
        "return saturate(V * (EdgeS * 0.68) + R * 0.016);",
        {"V": (df_vis, ""), "R": (df_refr, ""), "EdgeS": (p_edge, "")},
    )
    # Restrained cool silver-gray compressed air hairline + dust-gray wind wake; exposure-stabilized for noon & dungeons!
    base_col = custom(
        """float3 wakeCol = float3(0.60, 0.59, 0.56);
float3 crestCol = float3(0.80, 0.85, 0.91);
return lerp(wakeCol, crestCol, saturate(M.z));""",
        {"M": (masks, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    eye_pin = str(LIB.get_material_expression_input_names(eye_inv)[0])
    wire(base_col, "", eye_inv, eye_pin)
    emissive = custom(
        """float3 safeInv = clamp(InvCol, BaseCol * 0.35, BaseCol * 1.45);
return lerp(BaseCol, safeInv, 0.45);""",
        {"BaseCol": (base_col, ""), "InvCol": (eye_inv, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )

    out(blend_n, "", u.MaterialProperty.MP_NORMAL)
    out(ior, "", u.MaterialProperty.MP_REFRACTION)
    out(opacity, "", u.MaterialProperty.MP_OPACITY)
    out(emissive, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    errors = [str(e) for e in LIB.recompile_material(mat)]
    if errors:
        raise RuntimeError("M_ShieldKineticWave compile failed:\n" + "\n".join(errors))
    EAL.set_metadata_tag(mat, "ShieldFX.Revision", REVISION)
    if not EAL.save_loaded_asset(mat, False):
        raise RuntimeError("Failed saving M_ShieldKineticWave")
    print("SHIELD_FX_SAVED", mat.get_path_name(), flush=True)
    return mat


def save_dynamic_mesh(name: str, verts, normals, uvs, tris, material):
    buffers = u.GeometryScriptSimpleMeshBuffers()
    buffers.vertices = verts
    buffers.normals = normals
    buffers.uv0 = uvs
    buffers.triangles = tris
    mesh = u.DynamicMesh()
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(mesh, buffers)
    path = f"{DEST}/{name}"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    asset, status = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(
        mesh,
        path,
        u.GeometryScriptCreateNewStaticMeshAssetOptions(
            enable_recompute_normals=False,
            enable_recompute_tangents=True,
            enable_collision=False,
        ),
    )
    if not asset or status != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"Failed creating static mesh {path}: {status}")
    # Preserve native Material_0 slot name matching MeshDescription polygon group!
    asset.set_material(0, material)
    EAL.set_metadata_tag(asset, "ShieldFX.Revision", REVISION)
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {path}")
    print("SHIELD_FX_SAVED", asset.get_path_name(), f"verts={len(verts)} tris={len(tris)}", flush=True)
    return asset


def build_fan_arc_mesh(material):
    """SM_ShieldSlam_FanArc: 280-tri sculpted 120-deg swept 3D air-plow shell + trailing horizontal slipstream wake.
    UE axes: +X forward, +Y right, +Z up. UV.x runs 0 (right +60 deg) -> 1 (outer-left -60 deg) matching left-arm outward sweep!
    Unit outer radius = 100 cm.
    """
    verts, normals, uvs, tris = [], [], [], []
    ang_segs = 20

    def append_grid(rows_xyz, rows_nrm, rows_uv, flip=False):
        base = len(verts)
        ni = len(rows_xyz) - 1
        nj = len(rows_xyz[0]) - 1
        for i in range(ni + 1):
            for j in range(nj + 1):
                verts.append(rows_xyz[i][j])
                normals.append(rows_nrm[i][j])
                uvs.append(rows_uv[i][j])
        for i in range(ni):
            for j in range(nj):
                a = base + i * (nj + 1) + j
                b = a + (nj + 1)
                if flip:
                    tris.append(u.IntVector(a, a + 1, b))
                    tris.append(u.IntVector(a + 1, b + 1, b))
                else:
                    tris.append(u.IntVector(a, b, a + 1))
                    tris.append(u.IntVector(a + 1, b, b + 1))

    # Shell 1 (160 tris): Curved vertical C-bow shock front wall (readable from 1P eye-level & 3P shoulder!).
    # Top & bottom rows carry v_uv=0.0 so refraction feathers to exact 0.000 (zero hard rectangular top/bottom border!).
    wall_xyz, wall_nrm, wall_uv = [], [], []
    z_samples = [
        (-1.0, 0.00, -11.0),
        (-0.46, 0.58, -2.5),
        (0.0, 0.90, +7.0),
        (+0.46, 0.58, -1.5),
        (+1.0, 0.00, -10.0),
    ]
    for i in range(ang_segs + 1):
        u_frac = i / ang_segs
        ang = math.radians(60.0 - 120.0 * u_frac)  # +60 (right) -> -60 (outer-left)
        ca, sa = math.cos(ang), math.sin(ang)
        horn = math.sin(math.pi * u_frac)
        half_h = 11.0 + 13.5 * horn
        sweep_z_bias = -4.0 + 9.0 * u_frac
        r_row, n_row, uv_row = [], [], []
        for z_norm, v_uv, r_bow in z_samples:
            r = 93.5 + r_bow * (0.45 + 0.55 * horn)
            z = sweep_z_bias + z_norm * half_h
            r_row.append(u.Vector(r * ca, r * sa, z))
            n = u.Vector(ca, sa, z_norm * 0.35).normal()
            n_row.append(n)
            uv_row.append(u.Vector2D(u_frac, v_uv))
        wall_xyz.append(r_row)
        wall_nrm.append(n_row)
        wall_uv.append(uv_row)
    append_grid(wall_xyz, wall_nrm, wall_uv, flip=True)

    # Shell 2 (120 tris): Trailing horizontal curved slipstream wake peeling behind the leading shock ridge.
    wake_xyz, wake_nrm, wake_uv = [], [], []
    r_samples = [
        (44.0, 0.04, -5.0),
        (64.0, 0.36, -1.5),
        (82.0, 0.68, +1.8),
        (98.5, 0.92, +0.5),
    ]
    for i in range(ang_segs + 1):
        u_frac = i / ang_segs
        ang = math.radians(60.0 - 120.0 * u_frac)
        ca, sa = math.cos(ang), math.sin(ang)
        horn = math.sin(math.pi * u_frac)
        sweep_z_bias = -4.0 + 9.0 * u_frac
        r_row, n_row, uv_row = [], [], []
        for rad, v_uv, z_off in r_samples:
            r_eff = rad * (0.86 + 0.14 * horn)
            r_row.append(u.Vector(r_eff * ca, r_eff * sa, sweep_z_bias + z_off))
            n_row.append(u.Vector(0.0, 0.0, 1.0))
            uv_row.append(u.Vector2D(u_frac, v_uv))
        wake_xyz.append(r_row)
        wake_nrm.append(n_row)
        wake_uv.append(uv_row)
    append_grid(wake_xyz, wake_nrm, wake_uv, flip=True)

    return save_dynamic_mesh("SM_ShieldSlam_FanArc", verts, normals, uvs, tris, material)


def build_bash_dome_mesh(material):
    """SM_ShieldBash_Dome: 192-tri 3D forward-projecting concussive parabolic shock-cup facing +X.
    Unit outer radius = 100 cm, axial convex bow +26 cm along +X.
    """
    ang_segs = 24
    rad_segs = 4
    verts, normals, uvs, tris = [], [], [], []
    for i in range(ang_segs + 1):
        u_frac = i / ang_segs
        ang = 2.0 * math.pi * u_frac
        ca, sa = math.cos(ang), math.sin(ang)
        for j in range(rad_segs + 1):
            v_frac = j / rad_segs
            r = 8.0 + 92.0 * v_frac
            x = 26.0 * math.sin(math.pi * (0.10 + 0.90 * v_frac)) * (1.0 - 0.30 * v_frac)
            verts.append(u.Vector(x, r * ca, r * sa))
            normals.append(u.Vector(0.82, 0.57 * ca * v_frac, 0.57 * sa * v_frac).normal())
            uvs.append(u.Vector2D(u_frac, v_frac))
    for i in range(ang_segs):
        for j in range(rad_segs):
            a = i * (rad_segs + 1) + j
            b = a + (rad_segs + 1)
            tris.append(u.IntVector(a, a + 1, b))
            tris.append(u.IntVector(a + 1, b + 1, b))
    return save_dynamic_mesh("SM_ShieldBash_Dome", verts, normals, uvs, tris, material)


def build_charge_wake_mesh(material):
    """SM_ShieldCharge_Wake: 240-tri open-center swept aerodynamic slipstream shroud facing +X.
    Hugs outside the 52.5 cm buckler rim (r_inner = 29 cm so 1P sightline straight ahead is 100% unobstructed!)
    and sweeps backward -130 cm past the charging warrior's shoulders & flanks.
    UV.y runs 0.0 (feathered rear tail) -> 1.0 (feathered front bow-rim).
    """
    ang_segs = 24
    # (v_uv, x_cm, radius_y_cm, radius_z_cm, z_center_bias_cm)
    rings = [
        (0.00, -130.0, 74.0, 52.0, +4.0),
        (0.25, -84.0,  66.0, 48.0, +3.0),
        (0.55, -34.0,  55.0, 43.0, +2.0),
        (0.80, +4.0,   42.0, 36.0, +1.0),
        (0.93, +18.0,  33.0, 30.0,  0.0),
        (1.00, +24.0,  29.0, 27.0,  0.0),
    ]
    n_rings = len(rings)
    verts, normals, uvs, tris = [], [], [], []
    for i in range(ang_segs + 1):
        u_frac = i / ang_segs
        ang = 2.0 * math.pi * u_frac
        ca, sa = math.cos(ang), math.sin(ang)
        for j, (v_uv, x_cm, ry, rz, z_bias) in enumerate(rings):
            verts.append(u.Vector(x_cm, ry * ca, z_bias + rz * sa))
            # Outward flared aerodynamic normal so lighting/view-dot stays smooth from both 1P interior & 3P exterior
            normals.append(u.Vector(0.32, 0.95 * ca, 0.95 * sa).normal())
            uvs.append(u.Vector2D(u_frac, v_uv))
    for i in range(ang_segs):
        for j in range(n_rings - 1):
            a = i * n_rings + j
            b = a + n_rings
            tris.append(u.IntVector(a, a + 1, b))
            tris.append(u.IntVector(a + 1, b + 1, b))
    return save_dynamic_mesh("SM_ShieldCharge_Wake", verts, normals, uvs, tris, material)


def main():
    mat = build_shield_kinetic_wave_material()
    fan = build_fan_arc_mesh(mat)
    dome = build_bash_dome_mesh(mat)
    wake = build_charge_wake_mesh(mat)

    out_assets = [
        f"{DEST}/M_ShieldKineticWave",
        f"{DEST}/SM_ShieldSlam_FanArc",
        f"{DEST}/SM_ShieldBash_Dome",
        f"{DEST}/SM_ShieldCharge_Wake",
    ]
    receipt = {
        "revision": REVISION,
        "dest": DEST,
        "assets": [],
    }
    for ap in out_assets:
        p = disk_path(ap)
        if not p.is_file():
            raise RuntimeError(f"Expected saved uasset missing on disk: {p}")
        receipt["assets"].append({
            "package": ap,
            "path": str(p),
            "bytes": p.stat().st_size,
            "sha256": sha256(p),
        })
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print("SHIELD_FX_RECEIPT", RECEIPT_PATH, flush=True)


if __name__ == "__main__":
    main()
