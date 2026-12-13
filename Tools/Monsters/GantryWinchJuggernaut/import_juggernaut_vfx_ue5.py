"""UE 5.8 headless authoring script for GantryWinchJuggernaut V4 VFX & Volcanic Slag Boulder upgrade.

Outputs (all inside AlwaysCook /Game/Monsters/MineZombies/GantryWinchJuggernaut/VFX/):
  1. SM_GantrySlagBoulder         (5,120 tris LOD0 + 1,280 tris LOD1, Non-Nanite, baked Vertex Color crevices)
  2. M_GantrySlagBoulder          (SM6 PBR scanned basalt T_Rock_M_02_CA/NA + local-3D pixel-sharp Voronoi lava veins + FlightDir heat)
  3. NS_GantrySlagBoulderVFX      (4-layer proportion-matched volcanic boulder combustion: mantle tongues + comet tail + charcoal smoke + slag sparks)
  4. NS_JuggernautFireballCharge  (6-layer pure volumetric Boss fireball plasma core + inward crusher vortex flames + Mantaflow ribbons + pressure ring + sparks + heat-char wisps)

Zero modifications to any shared player Fireball, Meteor, Hot Oil, Torch, or Vefects assets.
"""
import json
import sys
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0, str(ROOT / "Tools/Skills"))

from build_fireball_assets import API, LIB, TOOLS, ref, emitters, setdata, put, assignments
from build_fireball_torch_burn import setup_emitter
from build_fireball_flames import FLOAT, VEC2, VEC3, POSITION, COLOR
from build_fireball_flight import user_parameter, expression
from build_fireball_slow_burn import smooth
from meteor_renderer_bindings import bind_impact_attributes

DEST = "/Game/Monsters/MineZombies/GantryWinchJuggernaut/VFX"
FBX_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\GantryWinchJuggernaut\Exports\VFX")
LOD0_FBX = FBX_DIR / "SM_GantrySlagBoulder_LOD0.fbx"
LOD1_FBX = FBX_DIR / "SM_GantrySlagBoulder_LOD1.fbx"

# Read-only approved AlwaysCook textures & SM6 VFX materials
ROCK_CA_TEX = "/Game/RuralAustralia/StaticMeshes/Rocks/Rock_M_02/T_Rock_M_02_CA"
ROCK_NA_TEX = "/Game/RuralAustralia/StaticMeshes/Rocks/Rock_M_02/T_Rock_M_02_NA"
NOISE_GRAY_TEX = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"

MAT_TRAIL_FLAME = "/Game/Skills/FireMagic20260921/MeteorCataclysmR8/MI_MeteorTrailFlameR9"
MAT_TORN_FLAME = "/Game/Skills/FireMagic20260921/MeteorCataclysmR8/MI_MeteorFlame01R9"
MAT_SMOKE = "/Game/Skills/FireMagic20260921/MeteorCataclysmR8/M_MeteorSmokeR8"
MAT_SPARK = "/Game/Skills/FireMagic20260921/MeteorCataclysmR8/M_MeteorSparkR8"

MAT_MOLTEN_AURA = "/Game/Skills/Fireball/MoltenCore20261128/M_FireballMoltenAura"
MAT_MOLTEN_FLAME = "/Game/Skills/Fireball/MoltenCore20261128/M_FireballMoltenFlame"
MAT_MOLTEN_RING = "/Game/Skills/Fireball/MoltenCore20261128/M_FireballMoltenRing"
MAT_MOLTEN_SPARK = "/Game/Skills/Fireball/MoltenCore20261128/M_FireballMoltenSpark"

EAL = u.EditorAssetLibrary
VEC4 = "/Script/CoreUObject.Vector4f"
SEED = "frac(float(Particles.UniqueID)*.61803398875+.173)"
VAR = "frac(float(Particles.UniqueID)*.41421356237+.317)"
VAR2 = "frac(float(Particles.UniqueID)*.75487766625+.091)"
ANGLE = "(float(Particles.UniqueID)*2.39996323+.4)"
AGE = "Particles.Age"
N = "Particles.NormalizedAge"


def save_asset(asset):
    if isinstance(asset, u.NiagaraSystem):
        if not u.RainAssetEditor.compile_rain(asset, True):
            u.SystemLibrary.collect_garbage()
            if not u.RainAssetEditor.compile_rain(asset, True):
                raise RuntimeError("Niagara compile failed: " + asset.get_path_name())
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())
    u.log("JUGGERNAUT_V4_SAVED " + asset.get_path_name())
    return asset


def create_or_reset_material(asset_path: str):
    if EAL.does_asset_exist(asset_path):
        mat = u.load_asset(asset_path)
        LIB.delete_all_material_expressions(mat)
    else:
        folder, name = asset_path.rsplit("/", 1)
        mat = TOOLS.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError("Failed to create/load material: " + asset_path)
    return mat


def make_mat_helpers(mat, label: str):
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

    def vector(name, val):
        return node(u.MaterialExpressionVectorParameter, parameter_name=name, default_value=val)

    def custom(code, inputs, kind=u.CustomMaterialOutputType.CMOT_FLOAT1):
        pins = []
        for k in inputs:
            p = u.CustomInput()
            p.set_editor_property("input_name", k)
            pins.append(p)
        n = node(u.MaterialExpressionCustom, code=code, inputs=pins, output_type=kind)
        for k, (expr, ch) in inputs.items():
            wire(expr, ch, n, k)
        return n

    return node, wire, out, scalar, vector, custom


# ==============================================================================
# 1. PHOTOREAL SM6 VOLCANIC SLAG BOULDER MATERIAL (M_GantrySlagBoulder)
# ==============================================================================
def build_slag_boulder_material():
    """Charred scanned volcanic basalt + pixel-perfect 3D local-space Voronoi lava fissures + flowing magma convection."""
    ap = f"{DEST}/M_GantrySlagBoulder"
    mat = create_or_reset_material(ap)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)

    ca_tex = u.load_asset(ROCK_CA_TEX)
    na_tex = u.load_asset(ROCK_NA_TEX)
    noise_tex = u.load_asset(NOISE_GRAY_TEX)
    if not ca_tex or not na_tex or not noise_tex:
        raise RuntimeError("Missing scanned basalt rock textures or VFX noise texture")

    node, wire, out, scalar, vector, custom = make_mat_helpers(mat, "M_GantrySlagBoulder")
    uv = node(u.MaterialExpressionTextureCoordinate)
    vcol = node(u.MaterialExpressionVertexColor)
    wnorm = node(u.MaterialExpressionVertexNormalWS)
    wpos = node(u.MaterialExpressionWorldPosition)
    obj_pos = node(u.MaterialExpressionObjectPositionWS)
    time = node(u.MaterialExpressionTime)

    # Local 3D position via TransformPosition (World -> Local) for 100% seamless pixel-sharp 3D Voronoi lava veins!
    rel_ws = node(u.MaterialExpressionSubtract)
    wire(wpos, "", rel_ws, "A")
    wire(obj_pos, "", rel_ws, "B")
    local_dir_vec = node(
        u.MaterialExpressionTransform,
        transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
        transform_type=u.MaterialVectorCoordTransform.TRANSFORM_LOCAL,
    )
    wire(rel_ws, "", local_dir_vec, "")

    heat_p = scalar("Heat", 1.0)
    flight_dir = vector("FlightDir", u.LinearColor(1.0, 0.0, -0.25, 0.0))

    # Scanned volcanic basalt macro + micro detail
    uv_macro = custom("return UV * 1.45;", {"UV": (uv, "")}, u.CustomMaterialOutputType.CMOT_FLOAT2)
    uv_micro = custom("return UV * 5.20;", {"UV": (uv, "")}, u.CustomMaterialOutputType.CMOT_FLOAT2)

    ca_samp = node(u.MaterialExpressionTextureSample, texture=ca_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    wire(uv_macro, "", ca_samp, "UVs")
    na_macro = node(u.MaterialExpressionTextureSample, texture=na_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    wire(uv_macro, "", na_macro, "UVs")
    na_micro = node(u.MaterialExpressionTextureSample, texture=na_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    wire(uv_micro, "", na_micro, "UVs")

    noise_obj = node(
        u.MaterialExpressionTextureObject,
        texture=noise_tex,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
    )

    # Sharp craggy basalt tangent-space normal
    rock_n = custom(
        """float2 mxy = Macro.rg * 2.0 - 1.0;
float2 dxy = Micro.rg * 2.0 - 1.0;
float2 xy = (mxy * 1.10 + dxy * 0.48);
float z = sqrt(saturate(1.0 - dot(xy, xy)));
return normalize(float3(xy, max(0.22, z)));""",
        {"Macro": (na_macro, "RGB"), "Micro": (na_micro, "RGB")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )

    # Pixel-perfect 3D Voronoi fissure veins guided by sculpted VertexColor (R=3D valley, G=heated wall, B=ridge AO)!
    thermal = custom(
        """float lum = dot(CARGB, float3(0.299, 0.587, 0.114));
float roughScan = CAA;
float3 lp = LPos / max(10.0, length(LPos));

// Animated molten convection & triplanar-blended noise (zero UV seam!)
float2 uvA = lp.xy * 1.65 + float2(T * 0.08, -T * 0.11);
float2 uvB = lp.yz * 2.25 + float2(-T * 0.09, T * 0.07);
float2 uvC = lp.zx * 2.10 + float2(0.31, -T * 0.13);
float3 bw = abs(lp); bw /= max(0.001, bw.x + bw.y + bw.z);
float nFlow = Texture2DSample(NoiseTex, NoiseTexSampler, uvA).r * bw.z
            + Texture2DSample(NoiseTex, NoiseTexSampler, uvB).r * bw.x
            + Texture2DSample(NoiseTex, NoiseTexSampler, uvC).r * bw.y;
float nFine = Texture2DSample(NoiseTex, NoiseTexSampler, UV * 3.8 + float2(nFlow * 0.28, -nFlow * 0.22)).r;

// Crisp pixel-level 3D Voronoi fracture web in local rock space (breaks all triangle interpolation completely!)
float3 q = lp * 3.45 + float3(nFlow - 0.5, nFine - 0.5, (nFlow - nFine) * 0.6) * 0.72;
float3 cell = floor(q);
float3 f = frac(q);
float d1 = 10.0, d2 = 10.0;
for (int z = -1; z <= 1; z++)
for (int y = -1; y <= 1; y++)
for (int x = -1; x <= 1; x++)
{
    float3 id = cell + float3(x, y, z);
    float3 rnd = frac(sin(float3(
        dot(id, float3(127.1, 311.7, 74.7)),
        dot(id, float3(269.5, 183.3, 246.1)),
        dot(id, float3(113.5, 271.9, 124.6)))) * 43758.5453);
    float3 delta = float3(x, y, z) + 0.14 + 0.72 * rnd - f;
    float d = dot(delta, delta);
    if (d < d1) { d2 = d1; d1 = d; } else { d2 = min(d2, d); }
}
float vGap = sqrt(d2) - sqrt(d1);

// Razor-sharp magma capillaries inside sculpted 3D troughs (VCol.r) + fine hairline fracture veins across basalt faces!
float sculptedValley = saturate(VCol.r * 1.15 + (nFine - 0.5) * 0.28);
float sculptedRim = saturate(VCol.g * 0.95 + (nFlow - 0.5) * 0.22);
float rockCavity = saturate((0.46 - lum) * 2.1);

float mainVein = smoothstep(0.32, 0.84, sculptedValley + (0.14 - vGap) * 1.25);
float hairCrack = (1.0 - smoothstep(0.015, 0.088, vGap)) * smoothstep(0.18, 0.72, sculptedRim + rockCavity * 0.55 + nFine * 0.25);
float magmaMask = saturate(max(mainVein, hairCrack * 0.88));
float magmaHeart = saturate(smoothstep(0.58, 0.94, mainVein * (0.72 + 0.42 * nFlow)) + (1.0 - smoothstep(0.008, 0.042, vGap)) * sculptedValley * 0.90);

// Subtle leading-face aerodynamic heating (never washes out the dark basalt slabs!)
float fdLen = length(FlightDir);
float3 fd = fdLen > 0.01 ? (FlightDir / fdLen) : float3(0, 0, 0);
float leadDot = dot(normalize(WNorm), fd);
float leadHeat = smoothstep(0.12, 0.92, leadDot + (nFlow - 0.5) * 0.28) * saturate(fdLen * 4.0) * 0.42;

float pulse = 0.86 + 0.14 * sin(T * 6.4 + nFlow * 6.283);
float h = saturate(Heat);
float glow = saturate((magmaMask * (0.85 + 0.30 * nFlow) + leadHeat * (0.45 + 0.55 * sculptedRim)) * pulse) * h;
float core = saturate((magmaHeart * 0.95 + pow(leadHeat, 1.8) * 0.55) * pulse) * h;
return float4(glow, core, saturate(VCol.b), roughScan);""",
        {
            "UV": (uv_macro, ""),
            "CARGB": (ca_samp, "RGB"),
            "CAA": (ca_samp, "A"),
            "LPos": (local_dir_vec, ""),
            "VCol": (vcol, ""),
            "WNorm": (wnorm, ""),
            "FlightDir": (flight_dir, "RGB"),
            "Heat": (heat_p, ""),
            "T": (time, ""),
            "NoiseTex": (noise_obj, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT4,
    )

    # High-contrast charred iron-obsidian volcanic slag crust (dark stone vs fiery glowing fissures!)
    base = custom(
        """float3 gray = dot(CARGB, float3(0.2126, 0.7152, 0.0722)).xxx;
float3 basalt = lerp(gray, CARGB, 0.26) * float3(0.16, 0.145, 0.135) * lerp(0.55, 1.25, M.z);
basalt = clamp(basalt, float3(0.016, 0.014, 0.013), float3(0.095, 0.082, 0.074));
return lerp(basalt, float3(0.24, 0.04, 0.008), saturate(M.x * 0.82));""",
        {"CARGB": (ca_samp, "RGB"), "M": (thermal, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    metallic = custom(
        "return lerp(0.22 * M.z, 0.0, saturate(M.x * 1.4));",
        {"M": (thermal, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    rough = custom(
        "return lerp(clamp(0.66 + M.w * 0.28, 0.66, 0.94), 0.28, saturate(M.x));",
        {"M": (thermal, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    spec = node(u.MaterialExpressionConstant, r=0.32)

    emit_raw = custom(
        """float m = saturate(M.x);
float c0 = saturate(M.y);
// Rich blackbody magma curve: cold rock (0) -> smoldering crimson -> blazing orange -> white-gold molten heart!
float3 col = lerp(float3(0.62, 0.018, 0.001), float3(2.35, 0.28, 0.012), smoothstep(0.08, 0.48, m));
col = lerp(col, float3(4.45, 1.38, 0.16), smoothstep(0.46, 0.85, m + c0 * 0.25));
col = lerp(col, float3(6.80, 4.10, 1.45), smoothstep(0.72, 0.98, c0));
return col * (pow(m, 1.35) * 2.1 + pow(c0, 1.2) * 3.6);""",
        {"M": (thermal, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    inv = node(u.MaterialExpressionEyeAdaptationInverse)
    inv_pin = str(LIB.get_material_expression_input_names(inv)[0])
    wire(emit_raw, "", inv, inv_pin)

    slab = node(u.MaterialExpressionSubstrateShadingModels, shading_model_override=u.MaterialShadingModel.MSM_DEFAULT_LIT)
    slab_pins = [str(p) for p in LIB.get_material_expression_input_names(slab)]
    for pin, expr in [("BaseColor", base), ("Metallic", metallic), ("Normal", rock_n), ("Roughness", rough), ("Specular", spec)]:
        if pin in slab_pins:
            wire(expr, "", slab, pin)
    epin = next((p for p in slab_pins if "emissive" in p.lower()), None)
    if epin:
        wire(inv, "", slab, epin)

    out(base, "", u.MaterialProperty.MP_BASE_COLOR)
    out(metallic, "", u.MaterialProperty.MP_METALLIC)
    out(rock_n, "", u.MaterialProperty.MP_NORMAL)
    out(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    out(spec, "", u.MaterialProperty.MP_SPECULAR)
    out(inv, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)

    errors = [str(e) for e in LIB.recompile_material(mat)]
    if errors:
        raise RuntimeError("M_GantrySlagBoulder compile failed:\n" + "\n".join(errors))
    if hasattr(u, "DragonBreathAuthorLibrary"):
        u.DragonBreathAuthorLibrary.compile_material_assets([mat])
    return save_asset(mat)


# ==============================================================================
# 2. IMPORT SM_GantrySlagBoulder (LOD0 5,120 tris + LOD1 1,280 tris, Non-Nanite)
# ==============================================================================
def import_slag_boulder_mesh(mat):
    if not LOD0_FBX.is_file() or not LOD1_FBX.is_file():
        raise RuntimeError(f"Missing boulder FBX files in {FBX_DIR}")

    ap = f"{DEST}/SM_GantrySlagBoulder"
    task = u.AssetImportTask()
    task.filename = str(LOD0_FBX)
    task.destination_path = DEST
    task.destination_name = "SM_GantrySlagBoulder"
    task.replace_existing = True
    task.automated = True
    task.save = True

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    opts.static_mesh_import_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    opts.static_mesh_import_data.build_nanite = False
    opts.static_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    task.options = opts

    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    sm = u.load_asset(ap)
    if not sm:
        raise RuntimeError("Failed to import SM_GantrySlagBoulder")

    # Import LOD1 cleanly via StaticMeshEditorSubsystem
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.StaticMeshEditorSubsystem()
    if sm_sub:
        red_opts = u.StaticMeshReductionOptions()
        red_opts.auto_compute_lod_screen_size = True
        lod_cfgs = []
        for pct, ss in ((1.0, 1.0), (0.48, 0.30), (0.20, 0.12)):
            s = u.StaticMeshReductionSettings()
            s.percent_triangles = pct
            s.screen_size = ss
            lod_cfgs.append(s)
        red_opts.reduction_settings = lod_cfgs
        sm_sub.set_lods(sm, red_opts)
        u.log(f"JUGGERNAUT_V4_BOULDER_LODS count={sm_sub.get_lod_count(sm)}")

    # Disable Nanite explicitly (moving small dynamic projectile -> Non-Nanite standard!)
    try:
        nanite_cfg = sm.get_editor_property("nanite_settings")
        nanite_cfg.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", nanite_cfg)
    except Exception:
        pass

    # Assign our photoreal SM6 M_GantrySlagBoulder material
    sm.set_material(0, mat)
    if sm_sub:
        sm_sub.remove_collisions(sm)
    save_asset(sm)

    tris0 = sm_sub.get_number_triangles(sm, 0) if sm_sub else -1
    tris1 = sm_sub.get_number_triangles(sm, 1) if sm_sub and sm.get_num_lods() > 1 else -1
    bounds = sm.get_bounds()
    ext = bounds.box_extent
    u.log(f"JUGGERNAUT_V4_BOULDER_MESH LOD0={tris0} LOD1={tris1} EXTENT_CM=({ext.x:.1f},{ext.y:.1f},{ext.z:.1f})")
    return sm


# ==============================================================================
# NIAGARA HELPERS
# ==============================================================================
def create_clean_system(name: str, defaults, bounds_min, bounds_max):
    ap = f"{DEST}/{name}"
    donor = "/Game/Skills/FireMagic20260921/RealisticV5/NS_MeteorNaturalAfterfire"
    if EAL.does_asset_exist(ap):
        s = u.load_asset(ap)
    else:
        s = EAL.duplicate_asset(donor, ap)
    if not s:
        raise RuntimeError(f"Failed to load/duplicate donor into {ap}")
    for e in emitters(s):
        API.call_method("RemoveEmitter", (ref(s, e),))

    values = [{"name": "User." + k, "type": typ, "value": val} for k, typ, val in defaults]
    ok = False
    if hasattr(u, "RainAssetEditor") and hasattr(u.RainAssetEditor, "set_fluid_user_defaults"):
        ok = bool(u.RainAssetEditor.set_fluid_user_defaults(s, json.dumps(values)))
    if not ok:
        existing_vars = {
            str(v.get_editor_property("name"))
            for v in API.call_method("GetUserVariables", (s,)).get_editor_property("user_variables")
        }
        for k, typ, _ in defaults:
            if ("User." + k) not in existing_vars:
                user_parameter(s, k, typ)

    s.set_editor_property("warmup_time", 0.0)
    s.set_editor_property("warmup_tick_count", 0)
    s.set_editor_property("determinism", False)
    s.set_editor_property("fixed_bounds", u.Box(min=u.Vector(*bounds_min), max=u.Vector(*bounds_max)))
    return s


def add_continuous_layer(
    s, name, mat, rate_expr: str, local: bool, spawn: dict, update: dict,
    alignment="CustomAlignment", facing="FaceCamera", pivot_y=0.5, sort_hint=1,
):
    setup_emitter(s, name, mat, 10, local)
    expression(s, name, "EmitterUpdateScript", "SpawnRate", "SpawnRate", rate_expr)
    setdata(
        "SetRendererData",
        u.NiagaraExt_RendererData,
        ref(s, name, renderer=0),
        {
            "SubImageSize": {"X": 1, "Y": 1},
            "bSubImageBlend": False,
            "PivotInUVSpace": {"X": 0.5, "Y": pivot_y},
            "Alignment": alignment,
            "FacingMode": facing,
            "SortOrderHint": sort_hint,
            "bEnableCameraDistanceCulling": True,
            "MinCameraDistance": 0.0,
            "MaxCameraDistance": 12000.0,
        },
    )
    assignments(s, name, "ParticleSpawnScript", spawn)
    assignments(s, name, "ParticleUpdateScript", update)


# ==============================================================================
# 3. PROPORTION-MATCHED VOLCANIC SLAG BOULDER VFX (NS_GantrySlagBoulderVFX)
# ==============================================================================
def build_slag_boulder_niagara():
    """4-layer combustion VFX sized strictly for our ~40cm jagged slag boulder:
       1) BoulderMantleFlames (LocalSpace): Vefects roaring erosion flames hugging the rock perimeter
       2) SlagCometTail (WorldSpace): Tapered fiery arc wake streaming behind projectile
       3) CharcoalSmokeWake (WorldSpace): Dark billowing volcanic soot & ash contrast plume
       4) MoltenSlagSparks (WorldSpace): Crisp glowing molten sparks shedding off the boulder
    """
    mat_trail = u.load_asset(MAT_TRAIL_FLAME)
    mat_torn = u.load_asset(MAT_TORN_FLAME)
    mat_smoke = u.load_asset(MAT_SMOKE)
    mat_spark = u.load_asset(MAT_SPARK)
    if not all([mat_trail, mat_torn, mat_smoke, mat_spark]):
        raise RuntimeError("Missing Meteor R9 approved VFX materials for NS_GantrySlagBoulderVFX")

    s = create_clean_system(
        "NS_GantrySlagBoulderVFX",
        [
            ("Fade", FLOAT, "(Value=1.0)"),
            ("FlightDirection", VEC3, "(X=0.92,Y=0.0,Z=-0.38)"),
            ("FlightSpeed", FLOAT, "(Value=960.0)"),
            ("PreviousPosition", POSITION, "(X=0.0,Y=0.0,Z=0.0)"),
            ("CurrentPosition", POSITION, "(X=0.0,Y=0.0,Z=0.0)"),
        ],
        (-900, -900, -900),
        (900, 900, 900),
    )

    fdir = "normalize(User.FlightDirection + float3(0,0,-0.001))"
    side_a = f"normalize(cross({fdir}, float3(0,0,1) + float3(0.001,0,0)))"
    side_b = f"normalize(cross({fdir}, {side_a}))"
    ring_dir = f"({side_a} * cos({ANGLE}) + {side_b} * sin({ANGLE}))"
    env_fire = smooth("0", ".06", N) + "*(1-" + smooth(".42", "1", N) + ")"
    env_smoke = smooth("0", ".10", N) + "*(1-" + smooth(".44", "1", N) + ")"
    live_cool = "lerp(0.35, 1.0, saturate(User.Fade))"

    # 1. BoulderMantleFlames (LocalSpace): roaring flame tongues hugging the 40cm boulder perimeter & licking backward!
    z_s = f"({SEED}*1.45 - 0.725)"
    rad_xy = f"sqrt(max(0.08, 1.0 - ({z_s})*({z_s})))"
    surf_dir = f"normalize(float3({rad_xy}*cos({ANGLE}), {rad_xy}*sin({ANGLE}), {z_s}))"
    mantle_pos = f"{surf_dir} * (24.0 + 13.0 * {VAR}) - {fdir} * ({AGE} * (78.0 + 56.0 * {SEED}))"
    mantle_vis = {
        "Particles.Position": (POSITION, mantle_pos),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, f"normalize(-{fdir} + {surf_dir} * 0.34 + float3(0,0,0.001))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(38 + 20*{VAR}, 82 + 42*{SEED}) * float2(lerp(1.0, 0.32, {N}), lerp(0.86, 1.38, {N}))"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, lerp(0.58, 0.08, {N}), lerp(0.14, 0.006, {N}), 0.86 * saturate(User.Fade) * {env_fire})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.03 + 0.78 * pow({N}, 1.32), 1.0, 1.0, 1.0)"),
        "Particles.MaterialRandom": (FLOAT, VAR),
    }
    add_continuous_layer(
        s, "BoulderMantleFlames", mat_trail, "90.0 * saturate(User.Fade)", True,
        {"Particles.Lifetime": (FLOAT, f"0.16 + 0.09 * {VAR2}"), **mantle_vis},
        mantle_vis, alignment="CustomAlignment", pivot_y=0.82, sort_hint=3,
    )

    # 2. SlagCometTail (WorldSpace): tapered blazing fiery wake curving cleanly behind the parabolic arc!
    tail_off = f"{ring_dir} * (10.0 + 18.0 * {SEED})"
    tail_w = f"(52.0 + 22.0 * {VAR}) * lerp(1.05, 0.14, pow({N}, 0.82))"
    tail_h = f"(88.0 + 44.0 * {SEED}) * lerp(0.86, 1.48, {N})"
    tail_app = {
        "Particles.SpriteAlignment": (VEC3, f"normalize(-{fdir} + {ring_dir} * (0.14 + 0.14 * {N}))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2({tail_w}, {tail_h})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, lerp(0.46, 0.04, pow({N}, 0.82)), lerp(0.09, 0.004, {N}), 0.82 * {env_fire} * {live_cool})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.03 + 0.86 * pow({N}, 1.30), 1.0, 1.0, 1.0)"),
        "Particles.MaterialRandom": (FLOAT, SEED),
    }
    add_continuous_layer(
        s, "SlagCometTail", mat_torn, "clamp(User.FlightSpeed / 6.5, 95.0, 210.0) * saturate(User.Fade)", False,
        {
            "Particles.Lifetime": (FLOAT, f"0.22 + 0.12 * {VAR}"),
            "Particles.Position": (POSITION, f"lerp(User.PreviousPosition, User.CurrentPosition, {SEED}) + {tail_off}"),
            "Particles.Velocity": (VEC3, f"-{fdir} * (75.0 + 55.0 * {VAR}) + {tail_off} * 1.15 + float3(0,0,28.0)"),
            **tail_app,
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.Velocity": (VEC3, "Particles.Velocity * exp(-3.4 * Engine.DeltaTime) + float3(0,0,42.0) * Engine.DeltaTime"),
            **tail_app,
        },
        alignment="CustomAlignment", pivot_y=0.78, sort_hint=2,
    )

    # 3. CharcoalSmokeWake (WorldSpace): rich dark billowing volcanic soot & ash trail with warm inner ember belly!
    sm_off = f"{ring_dir} * (8.0 + 18.0 * {VAR})"
    sm_app = {
        "Particles.SpriteAlignment": (VEC3, "float3(0,0,1)"),
        "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0 + {AGE}*(24.0 - 48.0*{SEED})"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(64, 70) * (0.84 + 0.34 * {VAR}) * (0.68 + 1.42 * pow({N}, 0.78))"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(0.10, 0.09, 0.085, 0.72 * {env_smoke})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.16 + 0.84 * {N}, {SEED}, 0.44 * pow(1.0 - {N}, 2.4), 0)"),
        "Particles.MaterialRandom": (FLOAT, VAR2),
    }
    add_continuous_layer(
        s, "CharcoalSmokeWake", mat_smoke, "clamp(User.FlightSpeed / 14.0, 46.0, 96.0) * saturate(User.Fade)", False,
        {
            "Particles.Lifetime": (FLOAT, f"0.58 + 0.34 * {SEED}"),
            "Particles.Position": (POSITION, f"lerp(User.PreviousPosition, User.CurrentPosition, {VAR}) - {fdir} * 26.0 + {sm_off}"),
            "Particles.Velocity": (VEC3, f"-{fdir} * (36.0 + 34.0 * {SEED}) + {ring_dir} * (20.0 + 28.0 * {VAR2}) + float3(0,0,36.0)"),
            **sm_app,
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.Velocity": (VEC3, "Particles.Velocity * exp(-2.2 * Engine.DeltaTime) + float3(0,0,54.0) * Engine.DeltaTime"),
            **sm_app,
        },
        alignment="Unaligned", pivot_y=0.5, sort_hint=1,
    )

    # 4. MoltenSlagSparks (WorldSpace): bright streaking incandescent embers peeling off the spinning rock!
    sp_off = f"{ring_dir} * (18.0 + 20.0 * {SEED})"
    sp_app = {
        "Particles.SpriteAlignment": (VEC3, f"normalize(Particles.Velocity + float3(0,0,0.01))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(3.4 + 2.6*{VAR}, 20.0 + 26.0*{SEED}) * (1.0 - 0.42*{N})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, lerp(0.84, 0.14, {N}), lerp(0.32, 0.012, {N}), 0.96 * (1.0 - {smooth('.48','1',N)}))"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({N}, 1.0, 0, 0)"),
        "Particles.MaterialRandom": (FLOAT, VAR),
    }
    add_continuous_layer(
        s, "MoltenSlagSparks", mat_spark, "82.0 * saturate(User.Fade)", False,
        {
            "Particles.Lifetime": (FLOAT, f"0.30 + 0.28 * {VAR2}"),
            "Particles.Position": (POSITION, f"lerp(User.PreviousPosition, User.CurrentPosition, {VAR}) + {sp_off}"),
            "Particles.Velocity": (VEC3, f"-{fdir} * (130.0 + 160.0 * {SEED}) + {ring_dir} * (55.0 + 95.0 * {VAR}) + float3(0,0,40.0 * ({VAR2}-0.35))"),
            **sp_app,
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.Velocity": (VEC3, "Particles.Velocity * exp(-1.8 * Engine.DeltaTime) + float3(0,0,-220.0) * Engine.DeltaTime"),
            **sp_app,
        },
        alignment="CustomAlignment", pivot_y=0.5, sort_hint=4,
    )

    bind_impact_attributes(s)
    return save_asset(s)


# ==============================================================================
# 4. PURE VOLUMETRIC BOSS EMPOWERED FIREBALL CORE & CHARGE VORTEX (V4.2 POLISHED)
# ==============================================================================
def build_empowered_fireball_niagara():
    """6-layer realistic volcanic furnace fireball charge & core VFX (zero smooth ring, zero yellow blowout!):
       1) CoreFurnaceHeart: Controlled molten-orange fluid core filling center (zero donut hole, zero whiteout)
       2) WildCrownFlames: Jagged asymmetric leaping Vefects flame tongues breaking circular silhouette!
       3) VortexInflowTendrils: 3D crimson->orange spiral fire tongues pulled inward into left crusher jaws
       4) MantaflowCoreRibbons: Crisp inner turbulent fluid fire filaments inside the heart
       5) FurnaceEmberVortex: Swirling golden-white & orange sparks drawn into the jaws / streaming in flight
       6) VolcanicHeatCharSmoke: Dark ember-lit charcoal smoke wisps framing the fiery outer rim
    """
    mat_aura = u.load_asset(MAT_MOLTEN_AURA)
    mat_manta = u.load_asset(MAT_MOLTEN_FLAME)
    mat_spark = u.load_asset(MAT_MOLTEN_SPARK)
    mat_trail = u.load_asset(MAT_TRAIL_FLAME)
    mat_torn = u.load_asset(MAT_TORN_FLAME)
    mat_smoke = u.load_asset(MAT_SMOKE)
    if not all([mat_aura, mat_manta, mat_spark, mat_trail, mat_torn, mat_smoke]):
        raise RuntimeError("Missing approved Fireball/Meteor VFX materials for NS_JuggernautFireballCharge")

    s = create_clean_system(
        "NS_JuggernautFireballCharge",
        [
            ("ChargeAlpha", FLOAT, "(Value=1.0)"),
            ("Flight", FLOAT, "(Value=0.0)"),
            ("Scale", FLOAT, "(Value=1.0)"),
        ],
        (-300, -300, -300),
        (300, 300, 300),
    )

    ca = "clamp(User.ChargeAlpha, 0.08, 1.0)"
    sc = f"(max(0.25, User.Scale) * lerp(0.38, 1.04, {ca}))"
    fl = "saturate(User.Flight)"
    env_soft = smooth("0", ".16", N) + "*(1-" + smooth(".52", "1", N) + ")"
    env_fast = smooth("0", ".08", N) + "*(1-" + smooth(".48", "1", N) + ")"

    # 1. CoreFurnaceHeart: warm molten-orange core filling center cleanly (eliminates donut hole AND white-out glare!)
    z_a = f"({SEED}*1.4 - 0.7)"
    r_a = f"sqrt(max(0.05, 1.0 - ({z_a})*({z_a})))"
    core_dir = f"float3({r_a}*cos({ANGLE}), {r_a}*sin({ANGLE}), {z_a})"
    aura_common = {
        "Particles.Position": (POSITION, f"{core_dir} * (2.0 + 6.5 * {VAR}) * {sc}"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0 + {AGE}*(48.0 - 96.0*{SEED})"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(44.0 + 16.0*{SEED}, 44.0 + 16.0*{VAR}) * {sc} * (0.85 + 0.24*{N})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.54, 0.12, (0.44 + 0.16*{ca}) * {env_soft})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({VAR}, 0.95, 0.65 + 0.25*{ca}, 0.85 + 0.28*{ca})"),
        "Particles.MaterialRandom": (FLOAT, VAR),
    }
    add_continuous_layer(
        s, "CoreFurnaceHeart", mat_aura, "18.0", True,
        {"Particles.Lifetime": (FLOAT, f"0.32 + 0.16 * {SEED}"), **aura_common},
        aura_common, alignment="Unaligned", pivot_y=0.5, sort_hint=2,
    )

    # 2. WildCrownFlames: jagged, roaring, asymmetric Vefects fire tongues licking outward & upward (breaks circular edge!)
    z_w = f"({VAR2}*1.65 - 0.78)"
    r_w = f"sqrt(max(0.06, 1.0 - ({z_w})*({z_w})))"
    crown_dir = f"normalize(float3({r_w}*cos({ANGLE}), {r_w}*sin({ANGLE}), {z_w}))"
    crown_ch_pos = f"{crown_dir} * (8.0 + 18.0 * {SEED} + 22.0 * {N}) * {sc} + float3(0, 0, 26.0 * {N} * {sc})"
    crown_fl_pos = f"{crown_dir} * (10.0 + 16.0 * {SEED}) * {sc} + float3(-12.0 - 82.0 * {N}, 0, 0) * {sc}"
    crown_ch_al = f"normalize({crown_dir} + float3(0, 0, 0.58 + 0.35 * {VAR}))"
    crown_fl_al = f"normalize(float3(-1.0, {crown_dir}.y * 0.32, {crown_dir}.z * 0.32))"
    crown_common = {
        "Particles.Position": (POSITION, f"lerp({crown_ch_pos}, {crown_fl_pos}, {fl})"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, f"normalize(lerp({crown_ch_al}, {crown_fl_al}, {fl}))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(34.0 + 22.0*{VAR}, 74.0 + 48.0*{SEED}) * {sc} * float2(lerp(1.05, 0.28, {N}), lerp(0.84, 1.46, {N}))"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, lerp(0.54, 0.045, pow({N}, 0.78)), lerp(0.10, 0.003, {N}), (0.84 + 0.12*{ca}) * {env_fast})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.03 + 0.84 * pow({N}, 1.25), 1.0, 1.0, 1.0)"),
        "Particles.MaterialRandom": (FLOAT, SEED),
    }
    add_continuous_layer(
        s, "WildCrownFlames", mat_torn, f"lerp(58.0, 118.0, {ca})", True,
        {"Particles.Lifetime": (FLOAT, f"0.22 + 0.14 * {VAR}"), **crown_common},
        crown_common, alignment="CustomAlignment", pivot_y=0.80, sort_hint=4,
    )

    # 3. VortexInflowTendrils: 3D crimson->orange spiral fire ribbons sucked INWARD around left hydraulic crusher jaws!
    in_ang = f"({ANGLE} + {AGE} * (3.6 + 2.6 * {VAR}) * (({SEED} > 0.5) ? 1.0 : -1.0))"
    in_r = f"lerp(96.0 + 46.0 * {SEED}, 10.0 + 8.0 * {VAR}, pow({N}, 0.72)) * {sc}"
    in_x = f"lerp((({VAR2} - 0.40) * 82.0), 0.0, pow({N}, 0.78)) * {sc}"
    charge_pos = f"float3({in_x}, cos({in_ang}) * {in_r}, sin({in_ang}) * {in_r})"
    charge_align = f"normalize(float3(0,0,0) - ({charge_pos}) + float3(0, -sin({in_ang})*0.48, cos({in_ang})*0.48) * 38.0 + float3(0.001,0,0))"

    fl_ang = f"({ANGLE} + {AGE} * 2.4)"
    fl_r = f"(14.0 + 18.0 * {VAR}) * {sc} * lerp(1.0, 0.35, {N})"
    flight_pos = f"float3((14.0 - 108.0 * {N}) * {sc}, cos({fl_ang}) * {fl_r}, sin({fl_ang}) * {fl_r})"
    flight_align = f"normalize(float3(-1.0, cos({fl_ang}) * 0.24, sin({fl_ang}) * 0.24))"

    vortex_common = {
        "Particles.Position": (POSITION, f"lerp({charge_pos}, {flight_pos}, {fl})"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, f"normalize(lerp({charge_align}, {flight_align}, {fl}))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(24.0 + 16.0*{VAR}, 68.0 + 38.0*{SEED}) * {sc} * float2(lerp(0.55, 1.02, {N}), lerp(0.90, 1.36, {N}))"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, lerp(0.14, 0.68, {N}), lerp(0.015, 0.14, {N}), (0.78 + 0.16*{ca}) * {env_fast})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.05 + 0.78 * pow(1.0 - {N}, 1.15), 1.0, 1.0, 1.0)"),
        "Particles.MaterialRandom": (FLOAT, VAR),
    }
    add_continuous_layer(
        s, "VortexInflowTendrils", mat_trail, f"lerp(42.0, 96.0, {ca})", True,
        {"Particles.Lifetime": (FLOAT, f"0.26 + 0.15 * {VAR2}"), **vortex_common},
        vortex_common, alignment="CustomAlignment", pivot_y=0.74, sort_hint=3,
    )

    # 4. MantaflowCoreRibbons: rich textured inner fluid combustion swirling across the center!
    orb_a = f"({ANGLE} + {AGE} * (4.2 + 2.2 * {SEED}))"
    orb_tilt = f"(0.65 + 0.55 * {VAR2})"
    orb_r = f"(4.0 + 12.0 * {VAR}) * {sc}"
    orb_pos = f"float3(cos({orb_a}) * {orb_r} * 0.72 - 14.0 * {fl} * {N} * {sc}, sin({orb_a}) * {orb_r}, sin({orb_a} * 1.3 + {SEED}*6.28) * {orb_r} * {orb_tilt})"
    orb_tan = f"normalize(float3(-sin({orb_a}) * 0.72 - {fl} * 1.4, cos({orb_a}), cos({orb_a} * 1.3 + {SEED}*6.28) * {orb_tilt}))"
    manta_common = {
        "Particles.Position": (POSITION, orb_pos),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, orb_tan),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(42.0 + 18.0*{VAR}, 62.0 + 26.0*{SEED}) * {sc} * (0.85 + 0.26*{N})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, 0.58, 0.18, (0.60 + 0.14*{ca}) * {env_soft})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(frac({VAR} + {N} * 0.85), ({SEED} > 0.5) ? 1.0 : 0.0, 0.92 + 0.28*{ca}, 0.0)"),
        "Particles.MaterialRandom": (FLOAT, SEED),
    }
    add_continuous_layer(
        s, "MantaflowCoreRibbons", mat_manta, f"lerp(22.0, 42.0, {ca})", True,
        {"Particles.Lifetime": (FLOAT, f"0.28 + 0.16 * {VAR}"), **manta_common},
        manta_common, alignment="CustomAlignment", pivot_y=0.5, sort_hint=5,
    )

    # 5. FurnaceEmberVortex: crisp golden-white & orange sparks spiraling into the crusher jaws and streaming in flight!
    sp_ang = f"({ANGLE} + {AGE} * (5.6 + 3.8 * {VAR}) * (({SEED} > 0.5) ? 1.0 : -1.0))"
    sp_r_ch = f"lerp(116.0 + 48.0 * {SEED}, 14.0 + 16.0 * {VAR}, pow({N}, 0.78)) * {sc}"
    sp_pos_ch = f"float3((({VAR2}-0.5)*76.0)*(1.0-{N}*0.7)*{sc}, cos({sp_ang})*{sp_r_ch}, sin({sp_ang})*{sp_r_ch})"
    sp_al_ch = f"normalize(float3(0,0,0) - ({sp_pos_ch}) + float3(0, -sin({sp_ang})*0.55, cos({sp_ang})*0.55) * 45.0 + float3(0.001,0,0))"

    sp_r_fl = f"(18.0 + 28.0 * {SEED}) * {sc} * (0.75 + 0.65 * {N})"
    sp_pos_fl = f"float3((18.0 - 165.0 * {N}) * {sc}, cos({sp_ang})*{sp_r_fl}, sin({sp_ang})*{sp_r_fl})"
    sp_al_fl = "float3(-1, 0, 0)"

    spark_common = {
        "Particles.Position": (POSITION, f"lerp({sp_pos_ch}, {sp_pos_fl}, {fl})"),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteAlignment": (VEC3, f"normalize(lerp({sp_al_ch}, {sp_al_fl}, {fl}))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(3.4 + 2.6*{VAR}, 22.0 + 26.0*{SEED}) * {sc} * (1.0 - 0.35*{N})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, lerp(0.86, 0.20, {N}), lerp(0.40, 0.015, {N}), 0.96 * {env_fast})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({N}, 1.0, 0, 0)"),
        "Particles.MaterialRandom": (FLOAT, VAR),
    }
    add_continuous_layer(
        s, "FurnaceEmberVortex", mat_spark, f"lerp(48.0, 118.0, {ca})", True,
        {"Particles.Lifetime": (FLOAT, f"0.26 + 0.22 * {VAR2}"), **spark_common},
        spark_common, alignment="CustomAlignment", pivot_y=0.5, sort_hint=6,
    )

    # 6. VolcanicHeatCharSmoke: rich dark ember-lit charcoal smoke wisps framing the outer flames for dark-to-bright depth!
    hc_ang = f"({ANGLE} + {AGE} * 1.6)"
    hc_r = f"(28.0 + 26.0 * {VAR}) * {sc}"
    hc_pos = f"float3(-18.0 * {fl} * {N} * {sc} + ({VAR2}-0.5)*18.0*{sc}, cos({hc_ang})*{hc_r}, sin({hc_ang})*{hc_r} + {AGE}*34.0*(1.0-{fl}))"
    hc_common = {
        "Particles.Position": (POSITION, hc_pos),
        "Particles.Velocity": (VEC3, "float3(0,0,0)"),
        "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0 + {AGE}*(32.0 - 64.0*{SEED})"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(54.0 + 24.0*{SEED}, 58.0 + 24.0*{VAR}) * {sc} * (0.76 + 0.65*{N})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(0.08, 0.065, 0.058, 0.54 * {env_soft})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.20 + 0.78 * {N}, {SEED}, 0.58 * pow(1.0 - {N}, 1.9), 0)"),
        "Particles.MaterialRandom": (FLOAT, VAR2),
    }
    add_continuous_layer(
        s, "VolcanicHeatCharSmoke", mat_smoke, "38.0", True,
        {"Particles.Lifetime": (FLOAT, f"0.44 + 0.26 * {SEED}"), **hc_common},
        hc_common, alignment="Unaligned", pivot_y=0.5, sort_hint=1,
    )

    bind_impact_attributes(s)
    return save_asset(s)


# ==============================================================================
# 5. ROARING BOSS EMPOWERED FIREBALL COMET WAKE (NS_JuggernautFireballTrail)
# ==============================================================================
def build_empowered_fireball_trail_niagara():
    """World-space roaring crimson-orange Vefects fire comet tail + dark volcanic charcoal smoke + sparks for Boss Fireball flight!"""
    mat_trail = u.load_asset(MAT_TRAIL_FLAME)
    mat_torn = u.load_asset(MAT_TORN_FLAME)
    mat_smoke = u.load_asset(MAT_SMOKE)
    mat_spark = u.load_asset(MAT_SPARK)
    if not all([mat_trail, mat_torn, mat_smoke, mat_spark]):
        raise RuntimeError("Missing approved Meteor R9 materials for NS_JuggernautFireballTrail")

    s = create_clean_system(
        "NS_JuggernautFireballTrail",
        [
            ("Fade", FLOAT, "(Value=1.0)"),
            ("FlightDirection", VEC3, "(X=1.0,Y=0.0,Z=0.0)"),
            ("FlightSpeed", FLOAT, "(Value=1800.0)"),
            ("PreviousPosition", POSITION, "(X=0.0,Y=0.0,Z=0.0)"),
            ("CurrentPosition", POSITION, "(X=0.0,Y=0.0,Z=0.0)"),
        ],
        (-1200, -1200, -1200),
        (1200, 1200, 1200),
    )

    fdir = "normalize(User.FlightDirection + float3(0.001,0,0))"
    side_a = f"normalize(cross({fdir}, float3(0,0,1) + float3(0.001,0,0)))"
    side_b = f"normalize(cross({fdir}, {side_a}))"
    ring_dir = f"({side_a} * cos({ANGLE}) + {side_b} * sin({ANGLE}))"
    env_fire = smooth("0", ".05", N) + "*(1-" + smooth(".38", "1", N) + ")"
    env_smoke = smooth("0", ".08", N) + "*(1-" + smooth(".42", "1", N) + ")"
    live_cool = "lerp(0.32, 1.0, saturate(User.Fade))"

    # 1. FireballCometCore: blazing orange->crimson tapered fire stream right behind the giant fireball!
    c_off = f"{ring_dir} * (8.0 + 18.0 * {SEED})"
    c_w = f"(66.0 + 26.0 * {VAR}) * lerp(1.06, 0.14, pow({N}, 0.80))"
    c_h = f"(115.0 + 54.0 * {SEED}) * lerp(0.88, 1.52, {N})"
    c_app = {
        "Particles.SpriteAlignment": (VEC3, f"-{fdir}"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2({c_w}, {c_h})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, lerp(0.56, 0.05, pow({N}, 0.82)), lerp(0.12, 0.004, {N}), 0.88 * {env_fire} * {live_cool})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.02 + 0.86 * pow({N}, 1.32), 1.0, 1.0, 1.0)"),
        "Particles.MaterialRandom": (FLOAT, VAR),
    }
    add_continuous_layer(
        s, "FireballCometCore", mat_trail, "clamp(User.FlightSpeed / 6.5, 130.0, 260.0) * saturate(User.Fade)", False,
        {
            "Particles.Lifetime": (FLOAT, f"0.18 + 0.10 * {SEED}"),
            "Particles.Position": (POSITION, f"lerp(User.PreviousPosition, User.CurrentPosition, {SEED}) + {c_off}"),
            "Particles.Velocity": (VEC3, f"-{fdir} * (90.0 + 60.0 * {VAR}) + {c_off} * 0.75 + float3(0,0,20.0)"),
            **c_app,
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.Velocity": (VEC3, "Particles.Velocity * exp(-3.8 * Engine.DeltaTime) + float3(0,0,34.0) * Engine.DeltaTime"),
            **c_app,
        },
        alignment="CustomAlignment", pivot_y=0.80, sort_hint=3,
    )

    # 2. FireballTornFlames: jagged crimson tongues shearing off the flanks!
    t_off = f"{ring_dir} * (18.0 + 26.0 * {VAR})"
    t_w = f"(54.0 + 24.0 * {SEED}) * lerp(1.0, 0.14, pow({N}, 0.78))"
    t_h = f"(96.0 + 46.0 * {VAR2}) * lerp(0.84, 1.46, {N})"
    t_app = {
        "Particles.SpriteAlignment": (VEC3, f"normalize(-{fdir} + {ring_dir} * (0.20 + 0.16 * {N}))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2({t_w}, {t_h})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, lerp(0.28, 0.025, {N}), lerp(0.035, 0.002, {N}), 0.74 * {env_fire} * {live_cool})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.04 + 0.86 * pow({N}, 1.30), 1.0, 1.0, 1.0)"),
        "Particles.MaterialRandom": (FLOAT, SEED),
    }
    add_continuous_layer(
        s, "FireballTornFlames", mat_torn, "clamp(User.FlightSpeed / 12.0, 72.0, 145.0) * saturate(User.Fade)", False,
        {
            "Particles.Lifetime": (FLOAT, f"0.20 + 0.11 * {VAR}"),
            "Particles.Position": (POSITION, f"lerp(User.PreviousPosition, User.CurrentPosition, {VAR}) + {t_off}"),
            "Particles.Velocity": (VEC3, f"-{fdir} * (55.0 + 45.0 * {SEED}) + {t_off} * 1.25 + float3(0,0,26.0)"),
            **t_app,
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.Velocity": (VEC3, "Particles.Velocity * exp(-3.4 * Engine.DeltaTime) + float3(0,0,40.0) * Engine.DeltaTime"),
            **t_app,
        },
        alignment="CustomAlignment", pivot_y=0.76, sort_hint=2,
    )

    # 3. FireballCharcoalSmoke: billowing dark volcanic soot wake with warm orange inner glow!
    sm_off = f"{ring_dir} * (10.0 + 22.0 * {VAR})"
    sm_app = {
        "Particles.SpriteAlignment": (VEC3, "float3(0,0,1)"),
        "Particles.SpriteRotation": (FLOAT, f"{VAR}*360.0 + {AGE}*(26.0 - 52.0*{SEED})"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(76, 82) * (0.85 + 0.34 * {VAR}) * (0.72 + 1.45 * pow({N}, 0.78))"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(0.09, 0.08, 0.075, 0.68 * {env_smoke})"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.16 + 0.84 * {N}, {SEED}, 0.48 * pow(1.0 - {N}, 2.3), 0)"),
        "Particles.MaterialRandom": (FLOAT, VAR2),
    }
    add_continuous_layer(
        s, "FireballCharcoalSmoke", mat_smoke, "clamp(User.FlightSpeed / 22.0, 52.0, 96.0) * saturate(User.Fade)", False,
        {
            "Particles.Lifetime": (FLOAT, f"0.52 + 0.30 * {SEED}"),
            "Particles.Position": (POSITION, f"lerp(User.PreviousPosition, User.CurrentPosition, {VAR}) - {fdir} * 30.0 + {sm_off}"),
            "Particles.Velocity": (VEC3, f"-{fdir} * (38.0 + 32.0 * {SEED}) + {ring_dir} * (24.0 + 30.0 * {VAR2}) + float3(0,0,34.0)"),
            **sm_app,
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.Velocity": (VEC3, "Particles.Velocity * exp(-2.2 * Engine.DeltaTime) + float3(0,0,48.0) * Engine.DeltaTime"),
            **sm_app,
        },
        alignment="Unaligned", pivot_y=0.5, sort_hint=1,
    )

    # 4. FireballWakeSparks: crisp white-gold & orange embers streaming behind!
    sp_off = f"{ring_dir} * (20.0 + 26.0 * {SEED})"
    sp_app = {
        "Particles.SpriteAlignment": (VEC3, "normalize(Particles.Velocity + float3(0,0,0.01))"),
        "Particles.SpriteRotation": (FLOAT, "0"),
        "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
        "Particles.SpriteSize": (VEC2, f"float2(3.6 + 2.8*{VAR}, 26.0 + 32.0*{SEED}) * (1.0 - 0.42*{N})"),
        "Particles.SubImageIndex": (FLOAT, "0"),
        "Particles.Color": (COLOR, f"float4(1.0, lerp(0.86, 0.14, {N}), lerp(0.36, 0.012, {N}), 0.96 * (1.0 - {smooth('.46','1',N)}))"),
        "Particles.DynamicMaterialParameter": (VEC4, f"float4({N}, 1.0, 0, 0)"),
        "Particles.MaterialRandom": (FLOAT, VAR),
    }
    add_continuous_layer(
        s, "FireballWakeSparks", mat_spark, "95.0 * saturate(User.Fade)", False,
        {
            "Particles.Lifetime": (FLOAT, f"0.26 + 0.24 * {VAR2}"),
            "Particles.Position": (POSITION, f"lerp(User.PreviousPosition, User.CurrentPosition, {VAR}) + {sp_off}"),
            "Particles.Velocity": (VEC3, f"-{fdir} * (180.0 + 220.0 * {SEED}) + {ring_dir} * (60.0 + 100.0 * {VAR}) + float3(0,0,35.0 * ({VAR2}-0.35))"),
            **sp_app,
        },
        {
            "Particles.Position": (POSITION, "Particles.Position + Particles.Velocity * Engine.DeltaTime"),
            "Particles.Velocity": (VEC3, "Particles.Velocity * exp(-1.9 * Engine.DeltaTime) + float3(0,0,-140.0) * Engine.DeltaTime"),
            **sp_app,
        },
        alignment="CustomAlignment", pivot_y=0.5, sort_hint=4,
    )

    bind_impact_attributes(s)
    return save_asset(s)


def main():
    u.log("=== JUGGERNAUT_V4_VFX_AUTHOR_START ===")
    if not EAL.does_asset_exist(f"{DEST}/SM_GantrySlagBoulder") or not EAL.does_asset_exist(f"{DEST}/M_GantrySlagBoulder"):
        boulder_mat = build_slag_boulder_material()
        import_slag_boulder_mesh(boulder_mat)
    if not EAL.does_asset_exist(f"{DEST}/NS_GantrySlagBoulderVFX"):
        build_slag_boulder_niagara()
    build_empowered_fireball_niagara()
    build_empowered_fireball_trail_niagara()
    u.log("=== JUGGERNAUT_V4_VFX_AUTHOR_DONE ===")


if __name__ == "__main__":
    main()
