"""UE 5.8 headless import & authoring for MagicCrystalObelisk ShatterDeathV11.

All outputs live under AlwaysCook /Game/Monsters/MineZombies/MagicCrystalObelisk/ShatterDeathV11/:
  - Materials:
      M_MCO_ShatterCore   (SM6 opaque glowing freshly-cleaved sapphire fracture surface, param ShatterHeat)
      M_MCO_ShatterMist   (SM6 translucent billowing sapphire crystal dust/vapor cloud)
      M_MCO_ShatterSpark  (SM6 additive optical crystal glint/flash/streak sprite)
  - Meshes (Non-Nanite, LOD0+LOD1, zero collision):
      SM_MCO_ShatterPlinthRemnant
      SM_MCO_ShatterCrystal_{A,B,C,D}
      SM_MCO_ShatterBasalt_{A,B}
  - VFX:
      NS_MCO_DeathShatter (5-layer SM6 Niagara crystalline detonation + mist + glittering dust + crater vapor)
"""
import json
import sys
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0, str(ROOT / "Tools/Skills"))

from build_fireball_assets import API, LIB, TOOLS, ref, emitters, setdata, assignments
from build_fireball_torch_burn import setup_emitter
from build_fireball_flames import FLOAT, VEC2, VEC3, POSITION, COLOR
from build_fireball_flight import user_parameter, expression
from build_fireball_slow_burn import smooth

EAL = u.EditorAssetLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.StaticMeshEditorSubsystem()

OBELISK_ROOT = "/Game/Monsters/MineZombies/MagicCrystalObelisk"
DEST = OBELISK_ROOT + "/ShatterDeathV11"
MAT_DIR = DEST + "/Materials"
MESH_DIR = DEST + "/Meshes"
VFX_DIR = DEST + "/VFX"

SRC_FBX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MagicCrystalObelisk\ShatterDeathV11_20261213\FBX")
OUT_RECEIPT = Path(r"F:\FPSGAMEData\ArtProduction\MagicCrystalObelisk\ShatterDeathV11_20261213")
OUT_RECEIPT.mkdir(parents=True, exist_ok=True)

TEX_SAPPHIRE_NM = OBELISK_ROOT + "/Textures/T_MCO_Sapphire_NormalGL"
TEX_SAPPHIRE_ORM = OBELISK_ROOT + "/Textures/T_MCO_Sapphire_ORM"
TEX_NOISE = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"

MAT_DEEP_NAVY = OBELISK_ROOT + "/CombatV5/Materials/M_MCO_DeepNavy"
MAT_BASALT = OBELISK_ROOT + "/Materials/M_MCO_Obelisk_Basalt"
MAT_SHOCK_SAPPHIRE = OBELISK_ROOT + "/ShockRingV7/Materials/M_MCO_ShockSapphire"

VEC4 = "/Script/CoreUObject.Vector4f"
SEED = "frac(float(Particles.UniqueID)*.61803398875+.173)"
VAR = "frac(float(Particles.UniqueID)*.41421356237+.317)"
VAR2 = "frac(float(Particles.UniqueID)*.75487766625+.091)"
VAR3 = "frac(float(Particles.UniqueID)*.2971348219+.541)"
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
    u.log("MCO_SHATTER_SAVED " + asset.get_path_name())
    return asset


def create_or_reset_material(asset_path: str):
    if EAL.does_asset_exist(asset_path):
        mat = u.load_asset(asset_path)
        LIB.delete_all_material_expressions(mat)
    else:
        folder, name = asset_path.rsplit("/", 1)
        EAL.make_directory(folder)
        mat = TOOLS.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError("Failed creating material: " + asset_path)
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

    def custom(code, inputs, kind=u.CustomMaterialOutputType.CMOT_FLOAT3):
        pins = []
        for k in inputs:
            p = u.CustomInput()
            p.set_editor_property("input_name", k)
            pins.append(p)
        n = node(u.MaterialExpressionCustom, code=code, inputs=pins, output_type=kind)
        for k, (expr, ch) in inputs.items():
            wire(expr, ch, n, k)
        return n

    return node, wire, out, custom


# ==============================================================================
# 1. MATERIALS (M_MCO_ShatterCore, M_MCO_ShatterMist, M_MCO_ShatterSpark)
# ==============================================================================
def build_shatter_core_material():
    """Freshly cleaved glowing sapphire crystal fracture surface (driven by scalar ShatterHeat)."""
    ap = f"{MAT_DIR}/M_MCO_ShatterCore"
    mat = create_or_reset_material(ap)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    nm_tex = u.load_asset(TEX_SAPPHIRE_NM)
    orm_tex = u.load_asset(TEX_SAPPHIRE_ORM)
    noise_tex = u.load_asset(TEX_NOISE)
    if not all([nm_tex, orm_tex, noise_tex]):
        raise RuntimeError("Missing Obelisk sapphire/noise textures")

    node, wire, out, custom = make_mat_helpers(mat, "M_MCO_ShatterCore")
    uv = node(u.MaterialExpressionTextureCoordinate)
    nm = node(u.MaterialExpressionTextureSample, texture=nm_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    orm = node(u.MaterialExpressionTextureSample, texture=orm_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    noise = node(u.MaterialExpressionTextureSample, texture=noise_tex, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
    uv_noise = custom("return UV * 2.6;", {"UV": (uv, "")}, u.CustomMaterialOutputType.CMOT_FLOAT2)
    wire(uv_noise, "", noise, "UVs")

    heat = node(u.MaterialExpressionScalarParameter, parameter_name="ShatterHeat", default_value=1.0)
    fres = node(u.MaterialExpressionFresnel, exponent=2.1, base_reflect_fraction=0.04)

    base_col = custom(
        """float n = saturate(N);
return lerp(float3(0.008, 0.032, 0.115), float3(0.045, 0.19, 0.48), pow(n, 1.3));""",
        {"N": (noise, "R")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    emissive = custom(
        """float n = saturate(N);
float vein = smoothstep(0.26, 0.86, n);
float hotCore = smoothstep(0.60, 0.96, n);
float h = max(0.0, Heat);
float3 coolBase = float3(0.015, 0.14, 0.52) * (0.35 + 0.65 * vein);
float3 hotGlow = lerp(float3(0.06, 0.85, 3.8), float3(0.72, 2.95, 8.6), hotCore) * (0.42 + 0.58 * vein);
float3 rimGlow = float3(0.32, 1.85, 5.4) * Rim;
return coolBase * 0.45 + (hotGlow + rimGlow * 0.72) * h;""",
        {"N": (noise, "R"), "Heat": (heat, ""), "Rim": (fres, "")},
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )

    out(base_col, "", u.MaterialProperty.MP_BASE_COLOR)
    out(emissive, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(nm, "RGB", u.MaterialProperty.MP_NORMAL)
    out(orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    out(node(u.MaterialExpressionConstant, r=0.22), "", u.MaterialProperty.MP_ROUGHNESS)
    out(node(u.MaterialExpressionConstant, r=0.65), "", u.MaterialProperty.MP_SPECULAR)

    err = LIB.recompile_material(mat)
    if err:
        raise RuntimeError(f"M_MCO_ShatterCore compile error: {err}")
    return save_asset(mat)


def build_shatter_mist_material():
    """Soft volumetric billowing sapphire-cyan crystal dust/mist cloud sprite (zero hard box edges)."""
    ap = f"{MAT_DIR}/M_MCO_ShatterMist"
    mat = create_or_reset_material(ap)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_niagara_sprites", True)

    noise_tex = u.load_asset(TEX_NOISE)
    node, wire, out, custom = make_mat_helpers(mat, "M_MCO_ShatterMist")
    uv = node(u.MaterialExpressionTextureCoordinate)
    pcol = node(u.MaterialExpressionParticleColor)
    prnd = node(u.MaterialExpressionParticleRandom)
    dyn = node(u.MaterialExpressionDynamicParameter, param_names=["Erode", "Unused2", "Unused3", "Unused4"])
    time = node(u.MaterialExpressionTime)
    noise_obj = node(
        u.MaterialExpressionTextureObject,
        texture=noise_tex,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
    )

    cloud = custom(
        """float2 d = UV * 2.0 - 1.0;
float r2 = dot(d, d);
float radial = pow(saturate(1.0 - r2), 1.65);
float2 uvA = UV * 1.45 + float2(Rnd * 3.7 + T * 0.08, Rnd * 2.1 - T * 0.06);
float2 uvB = UV * 2.75 + float2(-Rnd * 2.9 - T * 0.11, Rnd * 4.3 + T * 0.09);
float nA = Texture2DSample(NoiseTex, NoiseTexSampler, uvA).r;
float nB = Texture2DSample(NoiseTex, NoiseTexSampler, uvB).r;
float fbm = nA * 0.62 + nB * 0.38;
float erode = saturate(Dyn.x);
float mask = smoothstep(erode * 0.65, erode * 0.65 + 0.42, radial * (0.48 + 0.95 * fbm));
float core = smoothstep(0.32, 0.92, radial * fbm);
float3 col = PCol * lerp(0.55, 1.85, core);
return float4(col, saturate(mask * PAlpha));""",
        {
            "UV": (uv, ""),
            "PCol": (pcol, "RGB"),
            "PAlpha": (pcol, "A"),
            "Rnd": (prnd, ""),
            "Dyn": (dyn, "RGBA"),
            "T": (time, ""),
            "NoiseTex": (noise_obj, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    rgb_out = custom("return C.rgb;", {"C": (cloud, "")}, u.CustomMaterialOutputType.CMOT_FLOAT3)
    a_out = custom("return C.a;", {"C": (cloud, "")}, u.CustomMaterialOutputType.CMOT_FLOAT1)

    out(rgb_out, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    out(a_out, "", u.MaterialProperty.MP_OPACITY)

    err = LIB.recompile_material(mat)
    if err:
        raise RuntimeError(f"M_MCO_ShatterMist compile error: {err}")
    return save_asset(mat)


def build_shatter_spark_material():
    """Additive crystalline glint, supernova flash & velocity-aligned energy streak sprite."""
    ap = f"{MAT_DIR}/M_MCO_ShatterSpark"
    mat = create_or_reset_material(ap)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_niagara_sprites", True)

    node, wire, out, custom = make_mat_helpers(mat, "M_MCO_ShatterSpark")
    uv = node(u.MaterialExpressionTextureCoordinate)
    pcol = node(u.MaterialExpressionParticleColor)
    dyn = node(u.MaterialExpressionDynamicParameter, param_names=["StarMix", "Unused2", "Unused3", "Unused4"])

    spark = custom(
        """float2 d = UV * 2.0 - 1.0;
float r = length(d);
float core = exp(-r * r * 6.5);
float halo = pow(saturate(1.0 - r), 2.4) * 0.55;
// Subtle 4-point crystal diffraction cross controlled by Dyn.x (0=pure orb/streak, 1=glint star)
float ax = exp(-abs(d.x) * 14.0) * pow(saturate(1.0 - abs(d.y)), 1.6);
float ay = exp(-abs(d.y) * 14.0) * pow(saturate(1.0 - abs(d.x)), 1.6);
float star = (ax + ay) * 0.45 * saturate(Dyn.x);
float intensity = saturate(core + halo + star) * PAlpha;
float3 col = lerp(PCol, PCol * 1.45 + float3(0.45, 0.85, 1.0), saturate(core * 0.8));
return col * intensity;""",
        {
            "UV": (uv, ""),
            "PCol": (pcol, "RGB"),
            "PAlpha": (pcol, "A"),
            "Dyn": (dyn, "RGBA"),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    out(spark, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    err = LIB.recompile_material(mat)
    if err:
        raise RuntimeError(f"M_MCO_ShatterSpark compile error: {err}")
    return save_asset(mat)


def ensure_ism_usage_on_shared_materials():
    """Ensure M_MCO_ShockSapphire and M_MCO_Obelisk_Basalt have InstancedStaticMesh usage flag enabled."""
    for mp in (MAT_SHOCK_SAPPHIRE, MAT_BASALT, MAT_DEEP_NAVY):
        m = u.load_asset(mp)
        if m and not m.get_editor_property("used_with_instanced_static_meshes"):
            m.set_editor_property("used_with_instanced_static_meshes", True)
            LIB.recompile_material(m)
            save_asset(m)


# ==============================================================================
# 2. STATIC MESHES (Non-Nanite, LOD0+LOD1, Zero Collision)
# ==============================================================================
def import_shatter_meshes(mat_core):
    EAL.make_directory(MESH_DIR)
    manifest = json.loads((SRC_FBX / "shatter_manifest.json").read_text(encoding="utf-8"))
    mat_navy = u.load_asset(MAT_DEEP_NAVY)
    mat_basalt = u.load_asset(MAT_BASALT)
    if not mat_navy or not mat_basalt:
        raise RuntimeError("Missing Obelisk DeepNavy or Basalt material")

    slot_map = {
        "M_Deep_Sapphire": mat_navy,
        "M_Obelisk_Basalt": mat_basalt,
        "M_ShatterCore": mat_core,
    }
    imported = {}
    for name, row in manifest.items():
        pkg = f"{MESH_DIR}/{name}"
        task = u.AssetImportTask()
        task.filename = str(SRC_FBX / row["lods"][0]["file"])
        task.destination_path = MESH_DIR
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.save = False

        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        opts.import_as_skeletal = False
        opts.import_mesh = True
        opts.import_textures = False
        opts.import_materials = False
        opts.import_animations = False
        sd = opts.static_mesh_import_data
        sd.combine_meshes = True
        sd.convert_scene = True
        sd.convert_scene_unit = False
        sd.auto_generate_collision = False
        sd.generate_lightmap_u_vs = False
        sd.build_nanite = False
        sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        sd.vertex_color_import_option = u.VertexColorImportOption.REPLACE
        task.options = opts

        TOOLS.import_asset_tasks([task])
        sm = EAL.load_asset(pkg)
        if not isinstance(sm, u.StaticMesh):
            raise RuntimeError(f"Failed importing {pkg}")

        # Explicit Non-Nanite (moving shatter shards / temporary debris!)
        try:
            nc = sm.get_editor_property("nanite_settings")
            nc.set_editor_property("enabled", False)
            sm.set_editor_property("nanite_settings", nc)
        except Exception:
            pass

        if name == "SM_MCO_ShatterPlinthRemnant":
            red_opts = u.StaticMeshReductionOptions()
            red_opts.auto_compute_lod_screen_size = True
            lod_cfgs = []
            for pct, ss in ((1.0, 1.0), (0.45, 0.32), (0.19, 0.12)):
                s = u.StaticMeshReductionSettings()
                s.percent_triangles = pct
                s.screen_size = ss
                lod_cfgs.append(s)
            red_opts.reduction_settings = lod_cfgs
            SM_SUB.set_lods(sm, red_opts)
        else:
            for j, lod_info in enumerate(row["lods"][1:], 1):
                if SM_SUB.import_lod(sm, j, str(SRC_FBX / lod_info["file"])) < 0:
                    raise RuntimeError(f"LOD{j} import failed for {name}")
            try:
                SM_SUB.set_lod_screen_sizes(sm, [1.0, 0.22])
            except Exception:
                pass

        SM_SUB.remove_collisions(sm)

        bound = []
        for idx, entry in enumerate(sm.static_materials):
            label = str(entry.material_slot_name).split(".")[0]
            chosen = None
            for k, m_obj in slot_map.items():
                if k.lower() == label.lower() or k.lower() in label.lower():
                    chosen = (k, m_obj)
                    break
            if not chosen:
                raise RuntimeError(f"{name}: unmapped material slot {label}")
            sm.set_material(idx, chosen[1])
            bound.append(chosen[0])

        save_asset(sm)
        bb = sm.get_bounding_box()
        imported[name] = {
            "path": sm.get_path_name(),
            "slots": bound,
            "lods": SM_SUB.get_lod_count(sm),
            "tris0": row["lods"][0]["tris"],
            "tris1": row["lods"][1]["tris"] if len(row["lods"]) > 1 else 0,
            "min": [round(bb.min.x, 2), round(bb.min.y, 2), round(bb.min.z, 2)],
            "max": [round(bb.max.x, 2), round(bb.max.y, 2), round(bb.max.z, 2)],
        }
        u.log("MCO_SHATTER_MESH " + json.dumps(imported[name]))
    return imported


# ==============================================================================
# 3. BESPOKE SM6 NIAGARA SYSTEM (NS_MCO_DeathShatter)
# ==============================================================================
def add_layer(s, name, mat, rate_expr, local, spawn, update, alignment="Unaligned", facing="FaceCamera", sort_hint=1):
    setup_emitter(s, name, mat, 10, local)
    expression(s, name, "EmitterUpdateScript", "SpawnRate", "SpawnRate", rate_expr)
    setdata(
        "SetRendererData",
        u.NiagaraExt_RendererData,
        ref(s, name, renderer=0),
        {
            "SubImageSize": {"X": 1, "Y": 1},
            "bSubImageBlend": False,
            "PivotInUVSpace": {"X": 0.5, "Y": 0.5},
            "Alignment": alignment,
            "FacingMode": facing,
            "SortOrderHint": sort_hint,
            "bEnableCameraDistanceCulling": True,
            "MinCameraDistance": 0.0,
            "MaxCameraDistance": 14000.0,
        },
    )
    assignments(s, name, "ParticleSpawnScript", spawn)
    assignments(s, name, "ParticleUpdateScript", update)


def build_death_shatter_niagara(mat_mist, mat_spark):
    EAL.make_directory(VFX_DIR)
    ap = f"{VFX_DIR}/NS_MCO_DeathShatter"
    donor = "/Game/Skills/FireMagic20260921/RealisticV5/NS_MeteorNaturalAfterfire"
    if EAL.does_asset_exist(ap):
        s = u.load_asset(ap)
    else:
        s = EAL.duplicate_asset(donor, ap)
    if not s:
        raise RuntimeError(f"Failed creating Niagara system {ap}")
    for e in emitters(s):
        API.call_method("RemoveEmitter", (ref(s, e),))

    defaults = [
        ("BurstActive", FLOAT, "(Value=1.0)"),
        ("CraterMist", FLOAT, "(Value=1.0)"),
    ]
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
    s.set_editor_property("fixed_bounds", u.Box(min=u.Vector(-1800, -1800, -250), max=u.Vector(1800, 1800, 1400)))

    # Helper direction expressions in LocalSpace (component sits at Obelisk Base = floor Z=0, monolith spans Z=90..720 cm!)
    rad_dir = f"float3(cos({ANGLE}), sin({ANGLE}), 0.0)"
    z_col = f"(110.0 + 570.0 * {SEED})"  # Full vertical column of 7.2 m monolith!
    env_flash = f"(1.0 - {smooth('0.12', '1.0', N)})"
    env_mist = f"{smooth('0.0', '0.10', N)} * (1.0 - {smooth('0.45', '1.0', N)})"
    env_dust = f"{smooth('0.0', '0.06', N)} * (1.0 - {smooth('0.55', '1.0', N)})"

    # 1. DetonationCoreFlash: intense brief sapphire-white flash along monolith spine right at blast (t=0..0.34s)
    flash_pos = f"{rad_dir} * (15.0 + 45.0 * {VAR}) + float3(0, 0, 210.0 + 320.0 * {SEED})"
    flash_sz = f"lerp(240.0 + 140.0 * {VAR}, 860.0 + 320.0 * {VAR2}, pow({N}, 0.55))"
    add_layer(
        s, "DetonationCoreFlash", mat_spark, "90.0 * saturate(User.BurstActive)", True,
        {
            "Particles.Lifetime": (FLOAT, f"0.22 + 0.14 * {VAR2}"),
            "Particles.Position": (POSITION, flash_pos),
            "Particles.Velocity": (VEC3, "float3(0,0,0)"),
            "Particles.SpriteRotation": (FLOAT, f"{VAR} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2({flash_sz}, {flash_sz})"),
            "Particles.Color": (COLOR, f"float4(0.35, 1.65, 5.2, 0.85 * {env_flash})"),
            "Particles.DynamicMaterialParameter": (VEC4, "float4(0.85, 0, 0, 0)"),
            "Particles.MaterialRandom": (FLOAT, VAR),
        },
        {
            "Particles.SpriteSize": (VEC2, f"float2({flash_sz}, {flash_sz})"),
            "Particles.Color": (COLOR, f"float4(0.35, 1.65, 5.2, 0.85 * {env_flash})"),
            "Particles.DynamicMaterialParameter": (VEC4, "float4(0.85, 0, 0, 0)"),
        },
        alignment="Unaligned", sort_hint=4,
    )

    # 2. BlastSapphireMist: wispy deep-sapphire & glowing-cyan crystalline dust veil (never obscures shards/crater!)
    mist_speed = f"(320.0 + 520.0 * {VAR})"
    mist_drag_disp = f"({mist_speed} / 2.0) * (1.0 - exp(-2.0 * {AGE}))"
    mist_z_disp = f"(50.0 + 150.0 * {VAR2}) * (1.0 - exp(-1.6 * {AGE}))"
    mist_pos = f"{rad_dir} * (45.0 + 95.0 * {VAR3} + {mist_drag_disp}) + float3(0, 0, {z_col} + {mist_z_disp})"
    mist_sz = f"(165.0 + 130.0 * {VAR}) * lerp(0.55, 1.65, pow({N}, 0.65))"
    add_layer(
        s, "BlastSapphireMist", mat_mist, "290.0 * saturate(User.BurstActive)", True,
        {
            "Particles.Lifetime": (FLOAT, f"0.90 + 0.75 * {VAR2}"),
            "Particles.Position": (POSITION, mist_pos),
            "Particles.Velocity": (VEC3, "float3(0,0,0)"),
            "Particles.SpriteRotation": (FLOAT, f"{VAR} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2({mist_sz}, {mist_sz})"),
            "Particles.Color": (COLOR, f"float4(lerp(0.12, 0.015, {N}), lerp(0.72, 0.14, {N}), lerp(2.35, 0.52, {N}), 0.25 * {env_mist})"),
            "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.22 + 0.68 * pow({N}, 1.25), 0, 0, 0)"),
            "Particles.MaterialRandom": (FLOAT, VAR3),
        },
        {
            "Particles.Position": (POSITION, mist_pos),
            "Particles.SpriteRotation": (FLOAT, f"{VAR} * 360.0 + ({SEED} - 0.5) * 90.0 * {AGE}"),
            "Particles.SpriteSize": (VEC2, f"float2({mist_sz}, {mist_sz})"),
            "Particles.Color": (COLOR, f"float4(lerp(0.12, 0.015, {N}), lerp(0.72, 0.14, {N}), lerp(2.35, 0.52, {N}), 0.25 * {env_mist})"),
            "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.22 + 0.68 * pow({N}, 1.25), 0, 0, 0)"),
        },
        alignment="Unaligned", sort_hint=1,
    )

    # 3. CrystalDustFallout: 260 crisp fine glittering diamond-like sapphire crystal dust sparkles (never giant bokeh balls!)
    dust_spd = f"(360.0 + 820.0 * {VAR})"
    dust_disp = f"({dust_spd} / 1.45) * (1.0 - exp(-1.45 * {AGE}))"
    dust_vz = f"(120.0 + 380.0 * {VAR2})"
    dust_z = f"max(8.0, {z_col} + {dust_vz} * (1.0 - exp(-1.2 * {AGE})) / 1.2 - 190.0 * {AGE} * {AGE})"
    dust_pos = f"{rad_dir} * (20.0 + 65.0 * {VAR3} + {dust_disp}) + float3(0, 0, {dust_z})"
    twinkle = f"(0.28 + 0.72 * abs(sin({AGE} * (11.0 + 13.0 * {VAR2}) + {SEED} * 31.4)))"
    dust_sz = f"(7.5 + 11.5 * {VAR3}) * lerp(1.15, 0.35, {N})"
    add_layer(
        s, "CrystalDustFallout", mat_spark, "2100.0 * saturate(User.BurstActive)", True,
        {
            "Particles.Lifetime": (FLOAT, f"1.25 + 1.35 * {VAR2}"),
            "Particles.Position": (POSITION, dust_pos),
            "Particles.Velocity": (VEC3, "float3(0,0,0)"),
            "Particles.SpriteRotation": (FLOAT, f"{VAR} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2({dust_sz}, {dust_sz})"),
            "Particles.Color": (COLOR, f"float4(0.32, 1.65, 4.9, 0.92 * {env_dust} * {twinkle})"),
            "Particles.DynamicMaterialParameter": (VEC4, "float4(1.0, 0, 0, 0)"),
            "Particles.MaterialRandom": (FLOAT, VAR),
        },
        {
            "Particles.Position": (POSITION, dust_pos),
            "Particles.SpriteSize": (VEC2, f"float2({dust_sz}, {dust_sz})"),
            "Particles.Color": (COLOR, f"float4(0.32, 1.65, 4.9, 0.92 * {env_dust} * {twinkle})"),
        },
        alignment="Unaligned", sort_hint=3,
    )

    # 4. RadialEnergyStreaks: razor-sharp cyan-azure energy needles blasting outward at detonation
    st_dir = f"normalize(float3(cos({ANGLE}), sin({ANGLE}), ({VAR2} - 0.32) * 1.15))"
    st_spd = f"(1050.0 + 950.0 * {VAR})"
    st_pos = f"float3(0, 0, 160.0 + 460.0 * {SEED}) + {st_dir} * (45.0 + {st_spd} * {AGE} * (1.0 - 0.35 * {N}))"
    st_w = f"(16.0 + 14.0 * {VAR3}) * (1.0 - 0.65 * {N})"
    st_h = f"(130.0 + 170.0 * {VAR}) * (1.0 - 0.45 * {N})"
    add_layer(
        s, "RadialEnergyStreaks", mat_spark, "520.0 * saturate(User.BurstActive)", True,
        {
            "Particles.Lifetime": (FLOAT, f"0.24 + 0.18 * {VAR2}"),
            "Particles.Position": (POSITION, st_pos),
            "Particles.Velocity": (VEC3, f"{st_dir} * {st_spd}"),
            "Particles.SpriteAlignment": (VEC3, st_dir),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2({st_w}, {st_h})"),
            "Particles.Color": (COLOR, f"float4(0.45, 1.95, 5.8, 0.95 * (1.0 - {smooth('0.25', '1.0', N)}))"),
            "Particles.DynamicMaterialParameter": (VEC4, "float4(0.0, 0, 0, 0)"),
            "Particles.MaterialRandom": (FLOAT, VAR),
        },
        {
            "Particles.Position": (POSITION, st_pos),
            "Particles.SpriteAlignment": (VEC3, st_dir),
            "Particles.SpriteSize": (VEC2, f"float2({st_w}, {st_h})"),
            "Particles.Color": (COLOR, f"float4(0.45, 1.95, 5.8, 0.95 * (1.0 - {smooth('0.25', '1.0', N)}))"),
        },
        alignment="CustomAlignment", sort_hint=4,
    )

    # 5. CraterAfterMist: subtle wispy cold glowing sapphire vapor rising from the shattered plinth crater (keeps crater crisp!)
    cr_pos = f"{rad_dir} * (18.0 + 115.0 * {VAR} + 48.0 * {AGE}) + float3(0, 0, 42.0 + 38.0 * {SEED} + (65.0 + 55.0 * {VAR2}) * {AGE})"
    cr_sz = f"(95.0 + 75.0 * {VAR3}) * lerp(0.55, 1.45, {N})"
    add_layer(
        s, "CraterAfterMist", mat_mist, "14.0 * saturate(User.CraterMist)", True,
        {
            "Particles.Lifetime": (FLOAT, f"0.95 + 0.65 * {VAR2}"),
            "Particles.Position": (POSITION, cr_pos),
            "Particles.Velocity": (VEC3, "float3(0,0,0)"),
            "Particles.SpriteRotation": (FLOAT, f"{VAR} * 360.0"),
            "Particles.SpriteUVScale": (VEC2, "float2(1,1)"),
            "Particles.SpriteSize": (VEC2, f"float2({cr_sz}, {cr_sz})"),
            "Particles.Color": (COLOR, f"float4(0.05, 0.36, 1.25, 0.17 * {env_mist})"),
            "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.28 + 0.64 * pow({N}, 1.2), 0, 0, 0)"),
            "Particles.MaterialRandom": (FLOAT, VAR3),
        },
        {
            "Particles.Position": (POSITION, cr_pos),
            "Particles.SpriteRotation": (FLOAT, f"{VAR} * 360.0 + ({SEED} - 0.5) * 60.0 * {AGE}"),
            "Particles.SpriteSize": (VEC2, f"float2({cr_sz}, {cr_sz})"),
            "Particles.Color": (COLOR, f"float4(0.05, 0.36, 1.25, 0.17 * {env_mist})"),
            "Particles.DynamicMaterialParameter": (VEC4, f"float4(0.28 + 0.64 * pow({N}, 1.2), 0, 0, 0)"),
        },
        alignment="Unaligned", sort_hint=2,
    )

    return save_asset(s)


def main():
    u.log("=== MCO_SHATTER_V11_IMPORT_START ===")
    ensure_ism_usage_on_shared_materials()
    mat_core = build_shatter_core_material()
    mat_mist = build_shatter_mist_material()
    mat_spark = build_shatter_spark_material()
    meshes = import_shatter_meshes(mat_core)
    ns = build_death_shatter_niagara(mat_mist, mat_spark)

    receipt = {
        "materials": {
            "core": mat_core.get_path_name(),
            "mist": mat_mist.get_path_name(),
            "spark": mat_spark.get_path_name(),
        },
        "meshes": meshes,
        "niagara": ns.get_path_name(),
    }
    (OUT_RECEIPT / "import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log("=== MCO_SHATTER_V11_IMPORT_DONE ===")


if __name__ == "__main__":
    main()
