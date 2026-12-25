"""Author photorealistic & performance-friendly WaterImpactV2 materials + 5-layer NS_RiverBulletSplash.

Reuses already-resident BC7 assets (+0 MB new texture VRAM):
  - /Game/Fluids/RiverSplashNatural20260924/T_RiverSplashPacked (4x32 Mantaflow FLIP atlas)
  - /Game/WaterMaterials/Textures/T_Ocean_Foam (cellular whitewater froth)

Creates 4 SM6 TSR-clean materials (TemporalResponsiveness=1.0, ResponsiveAA=True, zero refraction):
  - /Game/Fluids/RiverPilot20260923/M_RiverCrownV2     (Full-range Mantaflow FLIP + Fresnel sunlit rim)
  - /Game/Fluids/RiverPilot20260923/M_RiverDropV2      (Velocity-stretched liquid ligaments + solar glint)
  - /Game/Fluids/RiverPilot20260923/M_RiverSprayMistV2 (Airy backlit atomized spray mist, low overdraw)
  - /Game/Fluids/RiverPilot20260923/M_RiverFoamRingV2  (Horizontal crater froth + broken foam ripples)

Upgrades /Game/Fluids/RiverPilot20260923/NS_RiverBulletSplash with User.Ballistic differentiation:
  - Footsteps/wading (User.Ballistic=0): gentle natural low splash (no regression!)
  - Firearm bullets  (User.Ballistic=1): 5-layer Worthington geyser + crown + sparkling droplets
                                         + airy spray mist + horizontal foam ring, with 3-tier LOD!
"""
import json
import sys
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0, str(ROOT / "Tools/Fluids"))
import author_river_pilot as b

SOURCE = ROOT / "SourceAssets/RiverSplashNatural20260924"
DEST = "/Game/Fluids/RiverPilot20260923"
ATLAS_PATH = "/Game/Fluids/RiverSplashNatural20260924/T_RiverSplashPacked"
FOAM_PATH = "/Game/WaterMaterials/Textures/T_Ocean_Foam"

LIB = u.MaterialEditingLibrary
EAL = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
API = u.get_default_object(u.NiagaraToolset_System)

FLOAT = "/Script/Niagara.NiagaraFloat"
V2 = "/Script/CoreUObject.Vector2f"
V3 = "/Script/CoreUObject.Vector3f"
V4 = "/Script/CoreUObject.Vector4f"
POSITION = "/Script/Niagara.NiagaraPosition"
COLOR = "/Script/CoreUObject.LinearColor"


def add_tsr_responsive(mat):
    mat.set_editor_property("enable_responsive_aa", True)
    tr_out = b.node(mat, u.MaterialExpressionTemporalResponsivenessOutput)
    tr_val = b.node(mat, u.MaterialExpressionConstant)
    tr_val.set_editor_property("r", 1.0)
    b.wire(tr_val, tr_out, "")


def create_or_update_material(name, build_fn, custom_code_map, lighting_mode=None):
    path = f"{DEST}/{name}"
    if EAL.does_asset_exist(path):
        mat = u.load_asset(path)
        if lighting_mode is not None:
            mat.set_editor_property("translucency_lighting_mode", lighting_mode)
        updated = 0
        for expr in list(LIB.get_material_expressions(mat)):
            if isinstance(expr, u.MaterialExpressionCustom):
                desc = str(expr.get_editor_property("description"))
                if desc in custom_code_map:
                    expr.set_editor_property("code", custom_code_map[desc])
                    updated += 1
        if updated == len(custom_code_map):
            b.save(mat)
            return mat
        # Rebuild clean graph if schema changed on our newly created V2 material
        LIB.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, DEST, u.Material, u.MaterialFactoryNew())
        if not mat:
            raise RuntimeError(f"Failed creating {path}")
    build_fn(mat)
    EAL.set_metadata_tag(mat, "WaterImpactV2.Revision", "20261225")
    b.save(mat)
    return mat


def build_crown_v2(atlas, valid_frames):
    sample_code = (SOURCE / "SplashSampleV2.hlsl").read_text(encoding="utf-8")
    shade_code = """
// Photorealistic sunlit aerated liquid shading (glassy translucent body -> bright crisp sunlit Fresnel foam crests)
float2 nxy = (Packed.rg * 2.0 - 1.0) * 0.92;
float nz = sqrt(saturate(1.0 - dot(nxy, nxy)));
float fresnelRim = pow(1.0 - saturate(nz), 2.1);
float froth = saturate(pow(saturate(Packed.b), 0.95) * 0.95 + fresnelRim * 0.50);
float3 clearWater = float3(0.26, 0.42, 0.46);
float3 sunlitFoam = float3(0.95, 0.98, 1.0);
float3 baseCol = lerp(clearWater, sunlitFoam, froth);
float op = Packed.a * lerp(0.46, 0.92, froth) * Alpha;
return float4(baseCol, op);
""".strip()

    def _build(m):
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        m.set_editor_property("allow_front_layer_translucency", False)
        LIB.set_base_material_usage(m, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES, True)

        uv = b.node(m, u.MaterialExpressionTextureCoordinate)
        age = b.node(m, u.MaterialExpressionParticleRelativeTime)
        color = b.node(m, u.MaterialExpressionParticleColor)
        dyn = b.node(m, u.MaterialExpressionDynamicParameter)
        dyn.set_editor_property("param_names", ["Variant", "UnusedY", "UnusedZ", "UnusedW"])

        tex = b.node(m, u.MaterialExpressionTextureObject)
        tex.set_editor_property("texture", atlas)
        tex.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

        fields = b.custom(
            m,
            sample_code,
            {
                "UV": uv,
                "Age": age,
                "Variant": dyn,
                "Atlas": tex,
                "EndFrames": (b.vector(m, "SplashValidFrames", valid_frames), "RGBA"),
            },
            4,
            "WaterV2_CrownSample",
        )
        shaded = b.custom(
            m,
            shade_code,
            {"Packed": fields, "Alpha": (color, "A")},
            4,
            "WaterV2_CrownShade",
        )
        rgb = b.node(m, u.MaterialExpressionComponentMask)
        rgb.set_editor_property("r", True); rgb.set_editor_property("g", True); rgb.set_editor_property("b", True); rgb.set_editor_property("a", False)
        b.wire(shaded, rgb, "")
        al = b.node(m, u.MaterialExpressionComponentMask)
        al.set_editor_property("r", False); al.set_editor_property("g", False); al.set_editor_property("b", False); al.set_editor_property("a", True)
        b.wire(shaded, al, "")

        fade = b.node(m, u.MaterialExpressionDepthFade)
        fade.set_editor_property("fade_distance_default", 2.5)
        b.wire(al, fade, "Opacity")
        b.prop(m, fade, "OPACITY")
        b.prop(m, rgb, "BASE_COLOR")

        normal = b.custom(
            m,
            "float2 n=(Packed.rg*2.0-1.0)*0.85; return normalize(float3(n, sqrt(saturate(1.0-dot(n,n)))));",
            {"Packed": fields},
            3,
            "WaterV2_CrownNormal",
        )
        b.prop(m, normal, "NORMAL")
        b.prop(m, b.custom(m, "return lerp(0.05, 0.34, saturate(Packed.b));", {"Packed": fields}, 1, "WaterV2_CrownRough"), "ROUGHNESS")
        b.prop(m, b.custom(m, "return 0.85 * saturate(Packed.a * 8.0);", {"Packed": fields}, 1, "WaterV2_CrownSpec"), "SPECULAR")
        b.prop(m, b.custom(m, "return float3(0.68, 0.82, 0.88) * saturate(Packed.b) * 0.075;", {"Packed": fields}, 3, "WaterV2_CrownEmissive"), "EMISSIVE_COLOR")
        add_tsr_responsive(m)

    return create_or_update_material(
        "M_RiverCrownV2",
        _build,
        {
            "WaterV2_CrownSample": sample_code,
            "WaterV2_CrownShade": shade_code,
            "WaterV2_CrownSpec": "return 0.85 * saturate(Packed.a * 8.0);",
            "WaterV2_CrownEmissive": "return float3(0.68, 0.82, 0.88) * saturate(Packed.b) * 0.075;",
        },
        lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE,
    )


def build_drop_v2():
    drop_code = (SOURCE / "DropShapeV2.hlsl").read_text(encoding="utf-8")

    def _build(m):
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        LIB.set_base_material_usage(m, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES, True)

        uv = b.node(m, u.MaterialExpressionTextureCoordinate)
        color = b.node(m, u.MaterialExpressionParticleColor)
        dyn = b.node(m, u.MaterialExpressionDynamicParameter)
        dyn.set_editor_property("param_names", ["Variant", "UnusedY", "UnusedZ", "UnusedW"])

        drop = b.custom(
            m,
            drop_code,
            {"UV": uv, "Alpha": (color, "A"), "Variant": dyn},
            4,
            "WaterV2_DropShape",
        )
        al = b.node(m, u.MaterialExpressionComponentMask)
        al.set_editor_property("r", False); al.set_editor_property("g", False); al.set_editor_property("b", False); al.set_editor_property("a", True)
        b.wire(drop, al, "")

        fade = b.node(m, u.MaterialExpressionDepthFade)
        fade.set_editor_property("fade_distance_default", 1.5)
        b.wire(al, fade, "Opacity")
        b.prop(m, fade, "OPACITY")

        base_col = b.custom(
            m,
            "float froth = saturate(Drop.r * 0.55 + Drop.g * 0.85 + smoothstep(0.45, 0.90, Variant) * 0.55); return lerp(float3(0.28, 0.42, 0.48), float3(0.94, 0.97, 1.0), froth);",
            {"Drop": drop, "Variant": dyn},
            3,
            "WaterV2_DropColor",
        )
        b.prop(m, base_col, "BASE_COLOR")
        b.prop(m, b.custom(m, "float2 p=(UV-0.5)*2.0; return normalize(float3(p*float2(0.75, 0.44), sqrt(saturate(1.0-dot(p,p)*0.65))+0.30));", {"UV": uv}, 3, "WaterV2_DropNormal"), "NORMAL")
        b.prop(m, b.scalar(m, "DropRoughness", 0.045), "ROUGHNESS")
        b.prop(m, b.scalar(m, "DropSpecular", 0.88), "SPECULAR")
        b.prop(m, b.custom(m, "return float3(0.78, 0.88, 0.95) * (Drop.g * 0.22 + Drop.r * 0.05);", {"Drop": drop}, 3, "WaterV2_DropGlint"), "EMISSIVE_COLOR")
        add_tsr_responsive(m)

    return create_or_update_material(
        "M_RiverDropV2",
        _build,
        {"WaterV2_DropShape": drop_code},
        lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE,
    )


def build_spray_mist_v2(foam_tex):
    mist_code = (SOURCE / "SprayMistV2.hlsl").read_text(encoding="utf-8")

    def _build(m):
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        m.set_editor_property("allow_front_layer_translucency", False)
        LIB.set_base_material_usage(m, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES, True)

        uv = b.node(m, u.MaterialExpressionTextureCoordinate)
        age = b.node(m, u.MaterialExpressionParticleRelativeTime)
        color = b.node(m, u.MaterialExpressionParticleColor)
        dyn = b.node(m, u.MaterialExpressionDynamicParameter)
        dyn.set_editor_property("param_names", ["Variant", "UnusedY", "UnusedZ", "UnusedW"])

        tex = b.node(m, u.MaterialExpressionTextureObject)
        tex.set_editor_property("texture", foam_tex)
        tex.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

        op = b.custom(
            m,
            mist_code,
            {"UV": uv, "Age": age, "Variant": dyn, "Alpha": (color, "A"), "FoamTex": tex},
            1,
            "WaterV2_MistOpacity",
        )
        fade = b.node(m, u.MaterialExpressionDepthFade)
        fade.set_editor_property("fade_distance_default", 12.0)
        b.wire(op, fade, "Opacity")
        b.prop(m, fade, "OPACITY")

        c_col = b.node(m, u.MaterialExpressionConstant3Vector)
        c_col.set_editor_property("constant", u.LinearColor(0.86, 0.92, 0.96, 1.0))
        b.prop(m, c_col, "BASE_COLOR")
        b.prop(m, b.scalar(m, "MistRoughness", 0.68), "ROUGHNESS")
        b.prop(m, b.scalar(m, "MistSpecular", 0.25), "SPECULAR")
        e_col = b.node(m, u.MaterialExpressionConstant3Vector)
        e_col.set_editor_property("constant", u.LinearColor(0.032, 0.040, 0.046, 1.0))
        b.prop(m, e_col, "EMISSIVE_COLOR")
        add_tsr_responsive(m)

    return create_or_update_material(
        "M_RiverSprayMistV2",
        _build,
        {"WaterV2_MistOpacity": mist_code},
        lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE,
    )


def build_foam_ring_v2(foam_tex):
    ring_code = (SOURCE / "FoamRingV2.hlsl").read_text(encoding="utf-8")

    def _build(m):
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        m.set_editor_property("allow_front_layer_translucency", False)
        LIB.set_base_material_usage(m, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES, True)

        uv = b.node(m, u.MaterialExpressionTextureCoordinate)
        age = b.node(m, u.MaterialExpressionParticleRelativeTime)
        color = b.node(m, u.MaterialExpressionParticleColor)
        dyn = b.node(m, u.MaterialExpressionDynamicParameter)
        dyn.set_editor_property("param_names", ["Variant", "UnusedY", "UnusedZ", "UnusedW"])

        tex = b.node(m, u.MaterialExpressionTextureObject)
        tex.set_editor_property("texture", foam_tex)
        tex.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

        op = b.custom(
            m,
            ring_code,
            {"UV": uv, "Age": age, "Variant": dyn, "Alpha": (color, "A"), "FoamTex": tex},
            1,
            "WaterV2_FoamRingOpacity",
        )
        fade = b.node(m, u.MaterialExpressionDepthFade)
        fade.set_editor_property("fade_distance_default", 3.0)
        b.wire(op, fade, "Opacity")
        b.prop(m, fade, "OPACITY")

        c_col = b.node(m, u.MaterialExpressionConstant3Vector)
        c_col.set_editor_property("constant", u.LinearColor(0.84, 0.91, 0.94, 1.0))
        b.prop(m, c_col, "BASE_COLOR")
        b.prop(m, b.scalar(m, "FoamRoughness", 0.36), "ROUGHNESS")
        b.prop(m, b.scalar(m, "FoamSpecular", 0.45), "SPECULAR")
        e_col = b.node(m, u.MaterialExpressionConstant3Vector)
        e_col.set_editor_property("constant", u.LinearColor(0.055, 0.072, 0.080, 1.0))
        b.prop(m, e_col, "EMISSIVE_COLOR")
        add_tsr_responsive(m)

    return create_or_update_material(
        "M_RiverFoamRingV2",
        _build,
        {"WaterV2_FoamRingOpacity": ring_code},
        lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE,
    )


def ensure_user_var(sys_obj, name, typ):
    existing = API.call_method("GetUserVariables", (sys_obj,)).export_text()
    if f'Name="User.{name}"' in existing:
        return
    v = u.NiagaraExt_UserVariable()
    v.import_text(f'(Name="User.{name}",Type=(ClassStructOrEnum="{typ}",UnderlyingType=2))')
    API.call_method("AddUserVariables", (sys_obj, [v]))


def build_niagara_system(crown_mat, drop_mat, mist_mat, ring_mat):
    s = b.own("NS_RiverBulletSplash", "/Game/Weapons/GunplayFX/NS_FPS_MuzzleSmokeShotV15")
    s.set_editor_property("determinism", False)
    s.set_editor_property("fixed_bounds", u.Box(min=u.Vector(-200, -200, -30), max=u.Vector(200, 200, 260)))

    for emitter in API.call_method("GetSystemSummary", (s,)).get_editor_property("emitters"):
        API.call_method("RemoveEmitter", (b.ref(s, str(emitter.get_editor_property("emitter_name"))),))

    ensure_user_var(s, "Strength", FLOAT)
    ensure_user_var(s, "Flow", V3)
    ensure_user_var(s, "DetailReduction", FLOAT)
    ensure_user_var(s, "Ballistic", FLOAT)

    enum_source = u.load_asset("/Game/NiagaraExamples/FX_Explosions/NS_Explosion_Small")
    torch = u.load_asset("/Game/Props/RomanColumn20260915/NS_TorchFlame")
    align_binding = json.loads(
        API.call_method("GetRendererData", (b.ref(torch, "NE_Flame_01", renderer=0),)).get_editor_property("property_values")
    )["SpriteAlignmentBinding"]

    phase = "frac(sin(float(Engine.System.RandomSeed)*0.0001)*43758.5453)"
    seed = f"frac(float(Particles.UniqueID)*0.61803399+{phase})"
    hseed = f"frac(float(Particles.UniqueID)*0.41421356+{phase}*0.731)"
    power = "clamp(User.Strength,0.18,1.35)"
    is_bullet = "(User.Ballistic>0.5)"

    def add_emitter(e_name, mat, count_expr, spawn_map, update_map, alignment="CustomAlignment", facing="FaceCamera", pivot_y=0.5, max_dist=11000, sort_hint=1):
        API.call_method("AddEmitter", (s, u.load_asset("/Game/Vefects/Free_Fire/Shared/Particles/NE_FireFlame"), e_name))
        top = API.call_method("GetEmitterTopology", (b.ref(s, e_name),))
        for script, prop, keep in [
            ("EmitterUpdateScript", "emitter_update_script", ["EmitterState"]),
            ("ParticleSpawnScript", "particle_spawn_script", ["InitializeParticle"]),
            ("ParticleUpdateScript", "particle_update_script", ["ParticleState"]),
        ]:
            for mod in top.get_editor_property(prop).get_editor_property("modules"):
                mname = str(mod.get_editor_property("module_name"))
                if mname not in keep:
                    API.call_method("RemoveModule", (b.ref(s, e_name, script, mname),))
        b.data("SetEmitterData", u.NiagaraExt_EmitterData, b.ref(s, e_name), {
            "bLocalSpace": False, "SimTarget": "CPUSim", "bInterpolatedSpawning": False, "bDeterminism": False,
        })
        for key, old, new in [("Life Cycle Mode", "System", "Self"), ("Loop Behavior", "Infinite", "Once")]:
            val = u.RainAssetEditor.read_input(enum_source, "Explosion", "EmitterUpdateScript", "EmitterState", key)
            b.put(s, e_name, "EmitterUpdateScript", "EmitterState", key,
                  val.replace("NewEnumerator0", "NewEnumerator1").replace(f'"{old}"', f'"{new}"'),
                  "/Script/NiagaraEditor.NiagaraExt_StackInputData_Enum")
        b.put(s, e_name, "EmitterUpdateScript", "EmitterState", "Loop Duration", "(Value=0.1)")
        API.call_method("AddModule", (b.ref(s, e_name, "EmitterUpdateScript"), u.load_asset("/Niagara/Modules/Emitter/SpawnBurst_Instantaneous")))
        b.put(s, e_name, "EmitterUpdateScript", "SpawnBurst_Instantaneous", "Spawn Count",
              f'(HlslExpression="{count_expr}")', "/Script/NiagaraEditor.NiagaraExt_StackInputData_HlslExpression")
        b.put(s, e_name, "EmitterUpdateScript", "SpawnBurst_Instantaneous", "Spawn Time", "(Value=0)")

        b.assign(s, e_name, "ParticleSpawnScript", spawn_map)
        b.assign(s, e_name, "ParticleUpdateScript", update_map)

        rref = b.ref(s, e_name, renderer=0)
        rdata = {
            "Material": mat.get_path_name(),
            "MaterialUserParamBinding": {"Parameter": {"Name": "None"}},
            "Alignment": alignment,
            "FacingMode": facing,
            "SubImageSize": {"X": 1, "Y": 1},
            "bSubImageBlend": False,
            "PivotInUVSpace": {"X": 0.5, "Y": pivot_y},
            "SortOrderHint": sort_hint,
            "bCastShadows": False,
            "bUseMaterialCutoutTexture": False,
            "CutoutTexture": None,
            "bEnableCameraDistanceCulling": True,
            "MinCameraDistance": 0,
            "MaxCameraDistance": max_dist,
        }
        if alignment == "CustomAlignment":
            rdata["SpriteAlignmentBinding"] = align_binding
        b.data("SetRendererData", u.NiagaraExt_RendererData, rref, rdata)
        if facing == "CustomFacingVector":
            vals = json.loads(API.call_method("GetRendererData", (rref,)).get_editor_property("property_values"))
            fb = vals["SpriteFacingBinding"]
            fb["rootName"] = "SpriteFacing"
            fb["paramMapVariable"]["name"] = "Particles.SpriteFacing"
            fb["dataSetName"] = "SpriteFacing"
            fb["cachedDisplayName"] = "Particles.SpriteFacing"
            b.data("SetRendererData", u.NiagaraExt_RendererData, rref, {"SpriteFacingBinding": fb})

    def vm_fade_out(start_age):
        t = f"saturate((Particles.NormalizedAge-{start_age})/{1.0 - start_age:.4f})"
        return f"(1.0-({t})*({t})*(3.0-2.0*({t})))"

    # 1) WaterGeyser: Dual-tiered Ballistic Worthington jet (tall plume + mid-stem bridge => zero gap at every phase!)
    geyser_cnt = "(User.Ballistic<0.5?0:(User.Strength<0.5?1:(Engine.Owner.LODDistance<2200?2:1)))"
    geyser_align = "normalize(float3(User.Flow.x*0.0019,User.Flow.y*0.0019,1.0))"
    geyser_fade = f"{vm_fade_out(0.76)}*saturate((11000.0-Engine.Owner.LODDistance)/2500.0)"
    is_mid_jet = "(fmod(float(Particles.UniqueID),2.0)>0.5)"
    geyser_w0 = f"({is_mid_jet}?(68.0+16.0*{seed}):(54.0+14.0*{seed}))"
    geyser_h0 = f"({is_mid_jet}?(88.0+24.0*{hseed}):(138.0+36.0*{hseed}))"
    add_emitter(
        "WaterGeyser",
        crown_mat,
        geyser_cnt,
        {
            "Particles.SplashOrigin": (POSITION, f"Engine.Owner.Position+float3((({seed}-0.5)*7.0),((({hseed}-0.5)*7.0)),-3.0)"),
            "Particles.Lifetime": (FLOAT, f"(0.58+0.14*{hseed})*(User.Strength<0.5?0.62:1.0)"),
            "Particles.DynamicMaterialParameter": (V4, f"float4({seed},0,0,0)"),
            "Particles.SpriteSize": (V2, f"float2({geyser_w0},{geyser_h0})*{power}"),
            "Particles.SpriteAlignment": (V3, geyser_align),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (V2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, "float4(1,1,1,1)"),
            "Particles.Position": (POSITION, "Engine.Owner.Position"),
        },
        {
            "Particles.Position": (POSITION, "Particles.SplashOrigin+float3(User.Flow.x,User.Flow.y,0.0)*Particles.Age*0.34"),
            "Particles.SpriteAlignment": (V3, geyser_align),
            "Particles.SpriteSize": (V2, f"float2({geyser_w0}*(0.86+0.26*Particles.NormalizedAge),{geyser_h0}*(0.78+0.30*sin(min(Particles.NormalizedAge*1.12,1.0)*3.14159)))*{power}"),
            "Particles.Color": (COLOR, f"float4(1,1,1,0.96*{geyser_fade})"),
        },
        alignment="CustomAlignment",
        facing="FaceCamera",
        pivot_y=0.80,
        max_dist=11000,
        sort_hint=3,
    )

    # 2) WaterCrown: Wide entry-crater collar seamlessly embracing geyser base (both bullets and footsteps!)
    crown_cnt = "(User.Strength<0.5?1:(Engine.Owner.LODDistance<2400?(User.Ballistic>0.5?2:1):1))"
    crown_w = f"({is_bullet}?(102.0+26.0*{seed}):(62.0+12.0*{seed}))*{power}"
    crown_h = f"({is_bullet}?(68.0+18.0*{hseed}):(50.0+12.0*{hseed}))*{power}"
    crown_fade = f"{vm_fade_out(0.74)}*saturate((11000.0-Engine.Owner.LODDistance)/2500.0)"
    add_emitter(
        "WaterCrown",
        crown_mat,
        crown_cnt,
        {
            "Particles.SplashOrigin": (POSITION, f"Engine.Owner.Position+float3((({seed}-0.5)*14.0),((({hseed}-0.5)*14.0)),0.0)"),
            "Particles.Lifetime": (FLOAT, f"(0.46+0.12*{hseed})*(User.Strength<0.5?0.62:1.0)"),
            "Particles.DynamicMaterialParameter": (V4, f"float4(frac({seed}+0.37),0,0,0)"),
            "Particles.SpriteSize": (V2, f"float2({crown_w},{crown_h})"),
            "Particles.SpriteAlignment": (V3, "float3(0,0,1)"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (V2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, "float4(1,1,1,1)"),
            "Particles.Position": (POSITION, "Engine.Owner.Position"),
        },
        {
            "Particles.Position": (POSITION, "Particles.SplashOrigin+float3(User.Flow.x,User.Flow.y,0.0)*Particles.Age*0.30"),
            "Particles.SpriteAlignment": (V3, "float3(0,0,1)"),
            "Particles.SpriteSize": (V2, f"float2({crown_w}*(0.88+0.30*Particles.NormalizedAge),{crown_h})"),
            "Particles.Color": (COLOR, f"float4(1,1,1,0.92*{crown_fade})"),
        },
        alignment="CustomAlignment",
        facing="FaceCamera",
        pivot_y=0.79,
        max_dist=11000,
        sort_hint=2,
    )

    # 3) WaterDrops: Fine varied-size sparkling ballistic droplets & pinch-off liquid ligaments
    drop_cnt = (
        "(User.Strength<0.5?(Engine.Owner.LODDistance<3500?5:2):"
        "(User.Ballistic>0.5?"
        "(Engine.Owner.LODDistance<1800?int(lerp(22.0,10.0,clamp(User.DetailReduction,0.0,1.0))):(Engine.Owner.LODDistance<4000?11:4)):"
        "(Engine.Owner.LODDistance<1800?10:(Engine.Owner.LODDistance<4000?6:2))))"
    )
    theta = f"({seed}*6.2831853)"
    # Tighter high-energy jet core + wider chaotic spray halo (power-law size & velocity variety!)
    size_var = f"(0.55+0.95*pow({hseed},1.6))"
    vert = f"({is_bullet}?(240.0+320.0*pow({hseed},0.85)):(185.0+100.0*{hseed}))"
    rad = f"({is_bullet}?(32.0+155.0*pow({seed},1.15)):(48.0+90.0*{seed}))"
    drop_vel = f"float3(cos({theta})*{rad},sin({theta})*{rad},{vert})*{power}+float3(User.Flow.xy*(0.55+0.75*{seed}),0.0)"
    drop_fade = f"{vm_fade_out(0.76)}*saturate((6800.0-Engine.Owner.LODDistance)/1500.0)"
    # Analytic lightly-damped ballistic arc: fast soar, natural air drag, crisp rain-back onto water!
    drop_pos = "Particles.SplashOrigin+Particles.SplashVelocity*((1.0-exp(-0.72*Particles.Age))/0.72)+float3(0,0,-490.0)*Particles.Age*Particles.Age"
    drop_cur_vel = "Particles.SplashVelocity*exp(-0.72*Particles.Age)+float3(0,0,-980.0)*Particles.Age"
    # Fine realistic droplet dimensions (0.9..2.5 cm wide, 2.2..8.5 cm stretched ligaments — never giant clipart petals!)
    drop_sz = f"float2((1.15+1.35*{seed})*{size_var},(2.4+min(length(Particles.Velocity)*0.011,5.6))*{size_var})*{power}"
    add_emitter(
        "WaterDrops",
        drop_mat,
        drop_cnt,
        {
            "Particles.SplashOrigin": (POSITION, f"Engine.Owner.Position+float3(cos({theta})*6.0,sin({theta})*6.0,4.0+14.0*{hseed})"),
            "Particles.SplashVelocity": (V3, drop_vel),
            "Particles.Lifetime": (FLOAT, f"clamp(2.0*{vert}*{power}/980.0,0.28,1.25)"),
            "Particles.DynamicMaterialParameter": (V4, f"float4({seed},0,0,0)"),
            "Particles.SpriteSize": (V2, f"float2(1.8,4.2)*{power}"),
            "Particles.SpriteAlignment": (V3, "float3(0,0,1)"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (V2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, "float4(1,1,1,1)"),
            "Particles.Position": (POSITION, "Engine.Owner.Position"),
        },
        {
            "Particles.Position": (POSITION, drop_pos),
            "Particles.Velocity": (V3, drop_cur_vel),
            "Particles.SpriteAlignment": (V3, "normalize(Particles.Velocity+float3(0.001,0,0))"),
            "Particles.SpriteSize": (V2, drop_sz),
            "Particles.Color": (COLOR, f"float4(1,1,1,(0.74+0.24*{seed})*{drop_fade})"),
        },
        alignment="CustomAlignment",
        facing="FaceCamera",
        pivot_y=0.5,
        max_dist=6800,
        sort_hint=4,
    )

    # 4) WaterSprayMist: Subtle torn backlit atomized spray veil (ballistic bullets ONLY, never obscures crown!)
    mist_cnt = "(User.Ballistic<0.5?0:(User.Strength<0.5?1:(Engine.Owner.LODDistance<2200?3:(Engine.Owner.LODDistance<4500?2:0))))"
    mist_vel = f"float3(cos({theta})*(36.0+46.0*{seed}),sin({theta})*(36.0+46.0*{seed}),88.0+72.0*{hseed})*{power}+float3(User.Flow.xy*0.52,0.0)"
    mist_pos = "Particles.SplashOrigin+Particles.SplashVelocity*((1.0-exp(-2.3*Particles.Age))/2.3)+float3(0,0,-35.0)*Particles.Age*Particles.Age"
    mist_dist = "saturate((4800.0-Engine.Owner.LODDistance)/1200.0)"
    add_emitter(
        "WaterSprayMist",
        mist_mat,
        mist_cnt,
        {
            "Particles.SplashOrigin": (POSITION, f"Engine.Owner.Position+float3(cos({theta})*10.0,sin({theta})*10.0,18.0+16.0*{hseed})"),
            "Particles.SplashVelocity": (V3, mist_vel),
            "Particles.Lifetime": (FLOAT, f"(0.68+0.36*{hseed})*(User.Strength<0.5?0.65:1.0)"),
            "Particles.DynamicMaterialParameter": (V4, f"float4({seed},0,0,0)"),
            "Particles.SpriteSize": (V2, f"float2(34.0,34.0)*{power}"),
            "Particles.SpriteAlignment": (V3, "float3(0,0,1)"),
            "Particles.SpriteRotation": (FLOAT, f"({seed}*360.0)"),
            "Particles.SpriteUVScale": (V2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, "float4(1,1,1,0.34)"),
            "Particles.Position": (POSITION, "Engine.Owner.Position+float3(0,0,22.0)"),
        },
        {
            "Particles.Position": (POSITION, mist_pos),
            "Particles.SpriteSize": (V2, f"float2(36.0+86.0*pow(Particles.NormalizedAge,0.72),36.0+86.0*pow(Particles.NormalizedAge,0.72))*(0.85+0.25*{seed})*{power}"),
            "Particles.Color": (COLOR, f"float4(1,1,1,0.34*{mist_dist})"),
        },
        alignment="Unaligned",
        facing="FaceCamera",
        pivot_y=0.5,
        max_dist=4800,
        sort_hint=1,
    )

    # 5) WaterFoamRing: Horizontal water-plane crater aeration + expanding broken foam ripples
    ring_cnt = "(Engine.Owner.LODDistance<8000?1:0)"
    ring_dist = "saturate((8000.0-Engine.Owner.LODDistance)/1800.0)"
    ring_max = f"({is_bullet}?164.0:82.0)*{power}"
    add_emitter(
        "WaterFoamRing",
        ring_mat,
        ring_cnt,
        {
            "Particles.SplashOrigin": (POSITION, "Engine.Owner.Position+float3(0,0,1.6)"),
            "Particles.Lifetime": (FLOAT, f"({is_bullet}?1.22:0.80)*(User.Strength<0.5?0.65:1.0)"),
            "Particles.DynamicMaterialParameter": (V4, f"float4({seed},0,0,0)"),
            "Particles.SpriteSize": (V2, f"float2(36.0,36.0)*{power}"),
            "Particles.SpriteFacing": (V3, "float3(0,0,1)"),
            "Particles.SpriteAlignment": (V3, f"float3(cos({theta}),sin({theta}),0.0)"),
            "Particles.SpriteRotation": (FLOAT, "0"),
            "Particles.SpriteUVScale": (V2, "float2(1,1)"),
            "Particles.SubImageIndex": (FLOAT, "0"),
            "Particles.Color": (COLOR, "float4(1,1,1,0.88)"),
            "Particles.Position": (POSITION, "Engine.Owner.Position+float3(0,0,1.6)"),
        },
        {
            "Particles.Position": (POSITION, "Particles.SplashOrigin+float3(User.Flow.x,User.Flow.y,0.0)*Particles.Age*0.14"),
            "Particles.SpriteFacing": (V3, "float3(0,0,1)"),
            "Particles.SpriteSize": (V2, f"float2(36.0+{ring_max}*pow(Particles.NormalizedAge,0.68),36.0+{ring_max}*pow(Particles.NormalizedAge,0.68))"),
            "Particles.Color": (COLOR, f"float4(1,1,1,({is_bullet}?0.84:0.52)*{ring_dist})"),
        },
        alignment="CustomAlignment",
        facing="CustomFacingVector",
        pivot_y=0.5,
        max_dist=8000,
        sort_hint=0,
    )

    EAL.set_metadata_tag(s, "RiverPilot.Polish", "5-water-impact-v2-ballistic")
    if not u.RainAssetEditor.compile_rain(s, True):
        raise RuntimeError("Full Niagara compile failed for NS_RiverBulletSplash")
    b.save(s)
    return s


def main():
    atlas = u.load_asset(ATLAS_PATH)
    foam = u.load_asset(FOAM_PATH)
    if not atlas or not foam:
        raise RuntimeError(f"Missing resident water textures: atlas={atlas} foam={foam}")

    manifest = json.loads((SOURCE / "bake-manifest.json").read_text(encoding="utf-8"))
    valid_frames = [float(min(manifest.get("empty_frames", {}).get(str(i), [33])) - 1) for i in range(4)]

    b.SAVED.clear()
    crown_m = build_crown_v2(atlas, valid_frames)
    drop_m = build_drop_v2()
    mist_m = build_spray_mist_v2(foam)
    ring_m = build_foam_ring_v2(foam)
    ns = build_niagara_system(crown_m, drop_m, mist_m, ring_m)

    stats = {}
    for m in (crown_m, drop_m, mist_m, ring_m):
        st = LIB.get_statistics(m)
        stats[m.get_name()] = {
            "asset": m.get_path_name(),
            "ps": int(st.num_pixel_shader_instructions),
            "vs": int(st.num_vertex_shader_instructions),
            "responsive_aa": bool(m.get_editor_property("enable_responsive_aa")),
        }

    receipt = {
        "revision": "water-bullet-splash-v2-20261225",
        "niagara": ns.get_path_name(),
        "materials": stats,
        "emitters": ["WaterGeyser", "WaterCrown", "WaterDrops", "WaterSprayMist", "WaterFoamRing"],
        "vram_delta_mb": 0.0,
        "reused_textures": [ATLAS_PATH, FOAM_PATH],
        "saved": list(b.SAVED),
    }
    receipt_path = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BallisticTracerCapsule_20261225/ue5_water_impact_v2_receipt.json")
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log("WATER_IMPACT_V2_SAVED " + json.dumps(receipt))


if __name__ == "__main__":
    main()
